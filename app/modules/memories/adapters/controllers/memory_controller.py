"""Recuerdos del álbum (M1, HU-01 a HU-06, RF-08, RF-12, RF-22).

Bajo /api/v1/albums/{album_id}/memories. Sin acceso al álbum, o un recuerdo
de otro álbum: 404 (D60); miembro sin permiso: 403 (RN-33).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Path, Query, Request, Response, status

from app.modules.memories.adapters.controllers.dependencies import (
    CurrentUser,
    UseCases,
)
from app.modules.memories.adapters.controllers.memory_errors import (
    FILE_RESPONSES,
    FORBIDDEN,
    INVALID,
    NOT_FOUND,
    UNAUTHORIZED,
    error_doc,
)
from app.modules.memories.adapters.controllers.memory_requests import (
    GenerateMemoryRequest,
)
from app.modules.memories.adapters.controllers.page_files import page_response
from app.modules.memories.adapters.presenters.memory_cursor import (
    decode_memory_cursor,
)
from app.modules.memories.adapters.presenters.memory_presenter import (
    present_memory,
    present_memory_page,
)
from app.modules.memories.adapters.presenters.memory_responses import (
    MemoryPageResponse,
    MemoryResponse,
)

# La etiqueta "memories" chocaría con el cliente de la app: el generador
# dart-dio nombra la clase raíz MemoriesApi (por el paquete memories_api) y
# cada etiqueta <Tag>Api.
memories_router = APIRouter(
    prefix="/api/v1/albums/{album_id}/memories", tags=["memory"]
)


Position = Annotated[int, Path(ge=1, le=1000, description="1 es la primera página.")]


@memories_router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    responses={401: UNAUTHORIZED, 403: FORBIDDEN, 404: NOT_FOUND, 422: INVALID},
)
def generate_memory(
    album_id: uuid.UUID,
    body: GenerateMemoryRequest,
    user: CurrentUser,
    use_cases: UseCases,
    background: BackgroundTasks,
) -> MemoryResponse:
    """Genera un recuerdo; el dueño y los editores (HU-01, HU-02, RN-33).
    Responde enseguida con status generating: las páginas se arman después
    (P1). La app consulta GET …/{memory_id} hasta que esté listo."""
    shown = use_cases.generate_memory().execute(
        user.id, album_id, body.title, body.choices()
    )
    background.add_task(use_cases.render_later(), album_id, shown.view.memory.id)
    return present_memory(shown)


@memories_router.get(
    "", responses={400: error_doc("invalid_cursor"), 401: UNAUTHORIZED, 404: NOT_FOUND}
)
def list_memories(
    album_id: uuid.UUID,
    user: CurrentUser,
    use_cases: UseCases,
    cursor: Annotated[
        str | None,
        Query(max_length=200, description="next_cursor de la página anterior."),
    ] = None,
) -> MemoryPageResponse:
    """Los recuerdos, del más reciente al más antiguo, de 30 en 30 (HU-04).
    Los ven todos los miembros (RN-60)."""
    after = decode_memory_cursor(cursor)
    page = use_cases.list_memories().execute(user.id, album_id, after)
    return present_memory_page(page)


@memories_router.get("/{memory_id}", responses={401: UNAUTHORIZED, 404: NOT_FOUND})
def get_memory(
    album_id: uuid.UUID, memory_id: uuid.UUID, user: CurrentUser, use_cases: UseCases
) -> MemoryResponse:
    """Un recuerdo (HU-05)."""
    shown = use_cases.get_memory().execute(user.id, album_id, memory_id)
    return present_memory(shown)


@memories_router.get(
    "/{memory_id}/pages/{position}/file",
    response_class=Response,
    responses=FILE_RESPONSES,
)
def get_memory_page_file(  # noqa: PLR0913 (ruta, petición y dependencias)
    album_id: uuid.UUID,
    memory_id: uuid.UUID,
    position: Position,
    request: Request,
    user: CurrentUser,
    use_cases: UseCases,
) -> Response:
    """Una página en JPEG de 1440 × 1800 (HU-05)."""
    page = use_cases.get_memory_page().execute(
        user.id, album_id, memory_id, position, thumbnail=False
    )
    return page_response(request, page)


@memories_router.get(
    "/{memory_id}/pages/{position}/thumbnail",
    response_class=Response,
    responses=FILE_RESPONSES,
)
def get_memory_page_thumbnail(  # noqa: PLR0913 (ruta, petición y dependencias)
    album_id: uuid.UUID,
    memory_id: uuid.UUID,
    position: Position,
    request: Request,
    user: CurrentUser,
    use_cases: UseCases,
) -> Response:
    """La misma página a 480 px de ancho, para la lista (HU-05)."""
    page = use_cases.get_memory_page().execute(
        user.id, album_id, memory_id, position, thumbnail=True
    )
    return page_response(request, page)


@memories_router.delete(
    "/{memory_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={401: UNAUTHORIZED, 403: FORBIDDEN, 404: NOT_FOUND},
)
def delete_memory(
    album_id: uuid.UUID, memory_id: uuid.UUID, user: CurrentUser, use_cases: UseCases
) -> Response:
    """Borra el recuerdo con sus páginas; el dueño, o el editor que lo generó
    (HU-06, RN-33). No hay forma de editarlo (RN-58)."""
    use_cases.delete_memory().execute(user.id, album_id, memory_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
