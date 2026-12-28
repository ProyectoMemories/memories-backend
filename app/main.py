"""Raíz de composición de la API (círculo Frameworks & Drivers).

Arma FastAPI, crea los adaptadores compartidos y monta cada módulo. Se usa una
fábrica (`create_app`) para que las pruebas armen la app con su propia
configuración. Uvicorn la llama con `--factory`.
"""

import asyncio
import logging
from collections.abc import AsyncIterator, Callable, Coroutine, Iterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Any, Literal

import redis
from fastapi import BackgroundTasks, Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.modules.albums.adapters.controllers.album_controller import (
    router as albums_router,
)
from app.modules.albums.adapters.controllers.cover_controller import cover_router
from app.modules.albums.adapters.controllers.description_controller import (
    descriptions_router,
)
from app.modules.albums.adapters.controllers.invitation_controller import (
    invitations_router,
)
from app.modules.albums.adapters.controllers.member_controller import members_router
from app.modules.albums.adapters.controllers.photo_controller import photos_router
from app.modules.albums.adapters.controllers.place_controller import places_router
from app.modules.albums.frameworks.composition import AlbumsModule
from app.modules.albums.frameworks.places import build_place_services
from app.modules.albums.frameworks.storage_cleanup import (
    build_photo_storage,
    clean_up_periodically,
)
from app.modules.albums.use_cases.photo_ports import PhotoStorage
from app.modules.albums.use_cases.place_ports import Geocoder
from app.modules.auth.adapters.controllers.admin_controller import admin_router
from app.modules.auth.adapters.controllers.legal_controller import legal_router
from app.modules.auth.adapters.controllers.router import router as auth_router
from app.modules.auth.frameworks.account_purge import purge_periodically
from app.modules.auth.frameworks.composition import AuthModule
from app.modules.auth.frameworks.superuser_seed import seed_from_file
from app.modules.memories.adapters.controllers.memory_controller import (
    memories_router,
)
from app.modules.memories.frameworks.composition import MemoriesModule
from app.modules.memories.frameworks.page_cleanup import (
    build_page_storage,
    clean_up_pages_periodically,
)
from app.modules.memories.use_cases.page_ports import (
    PageStorage,
)
from app.modules.users.adapters.controllers.router import router as users_router
from app.modules.users.frameworks.composition import UsersModule
from app.shared.adapters.deferred_email_sender import DeferredEmailSender
from app.shared.adapters.error_presenter import register_error_handlers
from app.shared.adapters.rate_limit import InMemoryRateLimiter, RateLimit
from app.shared.adapters.redis_rate_limiter import RedisRateLimiter, connect_redis
from app.shared.adapters.smtp_email_sender import SmtpEmailSender
from app.shared.frameworks.config import Settings, get_settings
from app.shared.frameworks.database import create_sessionmaker
from app.shared.use_cases.ports import EmailSender

logger = logging.getLogger(__name__)


class HealthResponse(BaseModel):
    status: Literal["ok"]


# Invitaciones a álbumes por cuenta y por minuto (D96, P5).
INVITATIONS_PER_MINUTE = 10
# Búsquedas de lugares por cuenta (D99 P1). El turno de 1 consulta por
# segundo al buscador lo arma albums/frameworks/places.py.
PLACE_SEARCHES_PER_MINUTE = 10
APP_VERSION = "0.1.0"


def open_request_scope(
    request: Request, background_tasks: BackgroundTasks
) -> Iterator[None]:
    """Una sesión de base por petición y los interactores que la usan.

    Lo que no se confirmó con commit se descarta al cerrar la sesión. Los
    correos diferidos se envían cuando la respuesta ya salió (D74); si no hay
    ninguno, `flush` no hace nada.
    """
    state = request.app.state
    deferred_email = DeferredEmailSender(state.email_sender)
    background_tasks.add_task(deferred_email.flush)
    with state.sessionmaker() as session:
        request.state.auth = state.auth_module.use_cases(session, deferred_email)
        request.state.users = state.users_module.use_cases(session)
        request.state.albums = state.albums_module.use_cases(session, deferred_email)
        request.state.memories = state.memories_module.use_cases(session)
        yield


def create_app(
    settings: Settings | None = None,
    email_sender: EmailSender | None = None,
    photo_storage: PhotoStorage | None = None,
    geocoder: Geocoder | None = None,
    page_storage: PageStorage | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    _configure_app_logging()
    email_sender = email_sender or SmtpEmailSender(
        settings.smtp_host, settings.smtp_port, settings.email_from
    )

    app = FastAPI(
        lifespan=_background_lifespan,
        title="Memories API",
        version=APP_VERSION,
        # scope="function": la sesión se cierra antes de enviar la respuesta,
        # así un SMTP lento en segundo plano no retiene una conexión (D74).
        dependencies=[Depends(open_request_scope, scope="function")],
    )
    app.state.settings = settings
    app.state.sessionmaker = create_sessionmaker(settings.database_url)
    # Un solo cliente de Redis para todos los contadores y la caché (D77).
    redis_client = (
        connect_redis(settings.redis_url.get_secret_value())
        if settings.redis_url is not None
        else None
    )
    app.state.rate_limiter = _build_rate_limiter(redis_client)
    # Otro contador: las invitaciones se cuentan por cuenta y con otro tope (D96).
    app.state.invitation_rate_limiter = _build_rate_limiter(
        redis_client, limit=INVITATIONS_PER_MINUTE
    )
    app.state.place_search_rate_limiter = _build_rate_limiter(
        redis_client, limit=PLACE_SEARCHES_PER_MINUTE
    )
    app.state.email_sender = email_sender
    app.state.auth_module = AuthModule(settings, email_sender)
    app.state.users_module = UsersModule()
    app.state.photo_storage = photo_storage or build_photo_storage(settings)
    places = build_place_services(settings, redis_client, APP_VERSION, geocoder)
    # albums cuenta los recuerdos y memories lee los álbumes, sin conocerse:
    # cada uno recibe aquí lo que necesita del otro (design de M1 §4).
    app.state.albums_module = AlbumsModule(
        settings.web_app_origin,
        app.state.photo_storage,
        places,
        # memories se arma después (necesita a albums): se busca al usarlo.
        lambda session: app.state.memories_module.memory_counter(session),
    )
    app.state.page_storage = page_storage or build_page_storage(settings)
    app.state.memories_module = MemoriesModule(
        settings,
        app.state.sessionmaker,
        app.state.page_storage,
        app.state.albums_module.memory_sources,
    )

    _add_cors(app, settings)
    register_error_handlers(app)
    _add_health(app)
    app.include_router(auth_router)
    app.include_router(legal_router)
    app.include_router(admin_router)
    app.include_router(users_router)
    app.include_router(albums_router)
    app.include_router(invitations_router)
    app.include_router(members_router)
    app.include_router(photos_router)
    app.include_router(descriptions_router)
    app.include_router(cover_router)
    app.include_router(places_router)
    app.include_router(memories_router)
    return app


def _build_rate_limiter(redis_client: redis.Redis | None, limit: int = 5) -> RateLimit:
    """Redis si hay REDIS_URL (conteo común a todos los procesos, D77).

    `limit` intentos por minuto: 5 por IP en auth (D62-F) y 10 por cuenta para
    invitar (D96) y buscar lugares (D99).
    """
    in_memory = InMemoryRateLimiter(limit=limit)
    if redis_client is None:
        return in_memory
    return RedisRateLimiter(redis_client, fallback=in_memory, limit=limit)


def _configure_app_logging() -> None:
    """Muestra los avisos INFO de la app (por ejemplo, cuántas cuentas borró la
    purga, D89). Uvicorn solo configura sus propios loggers; sin esto, los de
    `app.*` quedan en WARNING y no se ve que la purga corre."""
    app_logger = logging.getLogger("app")
    if app_logger.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s:     %(message)s"))
    app_logger.addHandler(handler)
    app_logger.setLevel(logging.INFO)


@asynccontextmanager
async def _background_lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Al arrancar aplica el archivo de superusuarios (D90); mientras la API
    corre, purga las cuentas eliminadas (D89) y limpia los archivos de fotos
    sin fila (D98) y las páginas de recuerdos sin fila (M1) cada cierto
    tiempo."""
    await _seed_superusers(app)
    async with _account_purge(app), _storage_cleanup(app), _page_cleanup(app):
        yield


async def _seed_superusers(app: FastAPI) -> None:
    """Con SUPERUSERS_FILE vacío (las pruebas) no hace nada. Un fallo se
    registra y la API arranca igual."""
    settings = app.state.settings
    if not settings.superusers_file:
        return
    try:
        await asyncio.to_thread(
            seed_from_file,
            app.state.sessionmaker,
            Path(settings.superusers_file),
            settings.privacy_policy_version,
        )
    except Exception:
        logger.exception("Superusuarios: no se pudo aplicar el archivo")


@asynccontextmanager
async def _account_purge(app: FastAPI) -> AsyncIterator[None]:
    """Con ACCOUNT_PURGE_INTERVAL_MINUTES=0 no corre."""
    interval = app.state.settings.account_purge_interval_minutes
    async with _repeating(
        interval, lambda: purge_periodically(app.state.sessionmaker, interval)
    ):
        yield


@asynccontextmanager
async def _storage_cleanup(app: FastAPI) -> AsyncIterator[None]:
    """Con STORAGE_CLEANUP_INTERVAL_MINUTES=0 no corre."""
    state = app.state
    interval = state.settings.storage_cleanup_interval_minutes
    async with _repeating(
        interval,
        lambda: clean_up_periodically(
            state.sessionmaker, state.photo_storage, interval
        ),
    ):
        yield


@asynccontextmanager
async def _page_cleanup(app: FastAPI) -> AsyncIterator[None]:
    """Con el mismo intervalo que la de fotos (STORAGE_CLEANUP_INTERVAL_MINUTES)."""
    state = app.state
    interval = state.settings.storage_cleanup_interval_minutes
    async with _repeating(
        interval,
        lambda: clean_up_pages_periodically(
            state.sessionmaker, state.page_storage, interval
        ),
    ):
        yield


@asynccontextmanager
async def _repeating(
    interval: int, start: Callable[[], Coroutine[Any, Any, None]]
) -> AsyncIterator[None]:
    """Corre la tarea mientras la API está arriba; con intervalo 0, no corre."""
    if interval == 0:
        yield
        return
    task = asyncio.create_task(start())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


def _add_cors(app: FastAPI, settings: Settings) -> None:
    # La cookie de renovación viaja con credenciales, por eso solo se acepta el
    # origen de la app web (D56, CLAUDE.md §9).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_app_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        # Sin esto el navegador esconde Retry-After y la app web no puede decir
        # cuántos segundos esperar tras un 429 (D70, D77).
        expose_headers=["Retry-After"],
    )


def _add_health(app: FastAPI) -> None:
    @app.get("/health", tags=["health"])
    def health() -> HealthResponse:
        """Responde si el proceso de la API está vivo."""
        return HealthResponse(status="ok")
