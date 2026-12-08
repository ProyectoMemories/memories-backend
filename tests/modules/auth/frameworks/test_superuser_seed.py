"""Archivo de superusuarios contra PostgreSQL: función, comando y arranque (D90)."""

import json
import logging
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session, sessionmaker

from app.main import create_app
from app.modules.auth.entities.errors import UsernameTakenError
from app.modules.auth.frameworks import seed_superusers
from app.modules.auth.frameworks.superuser_seed import seed_from_file
from app.modules.auth.use_cases.seed_superusers import SeedSuperusers
from app.shared.frameworks.database import create_sessionmaker
from tests.conftest import (
    PRIVACY_POLICY_VERSION,
    SECRET_KEY,
    WEB_APP_ORIGIN,
    FakeEmailSender,
    make_settings,
)

VERSION = "2026-11-borrador"


class _DbError(Exception):
    """Como el error de psycopg: trae el código de PostgreSQL."""

    def __init__(self, sqlstate: str) -> None:
        super().__init__(sqlstate)
        self.sqlstate = sqlstate


ENTRY = {
    "email": "vic@correo.com",
    "username": "vic.admin",
    "password": "clave-de-prueba-larga",
    "first_name": "Victor",
    "paternal_surname": "Vergara",
    "maternal_surname": None,
    "birth_date": "2000-01-31",
}


@pytest.fixture
def sessions(database_url: str) -> Iterator[sessionmaker[Session]]:
    made = create_sessionmaker(database_url)
    yield made
    made.kw["bind"].dispose()


def _file(tmp_path: Path, entries: object) -> Path:
    path = tmp_path / "superusers.json"
    path.write_text(json.dumps(entries), encoding="utf-8")
    return path


def _accounts(migrated_db: str) -> list[tuple[str, bool, str]]:
    with psycopg.connect(migrated_db) as connection:
        rows = connection.execute(
            "SELECT username, is_superuser, status::text FROM app_user ORDER BY 1"
        )
        return list(rows)


def test_crea_el_superusuario_y_puede_entrar(
    db_client: TestClient,
    sessions: sessionmaker[Session],
    migrated_db: str,
    tmp_path: Path,
) -> None:
    result = seed_from_file(sessions, _file(tmp_path, [ENTRY]), VERSION)

    assert result is not None and result.created == ["vic.admin"]
    assert _accounts(migrated_db) == [("vic.admin", True, "active")]
    login = db_client.post(
        "/api/v1/auth/login",
        json={
            "identifier": "vic.admin",
            "password": "clave-de-prueba-larga",
            "platform": "android",
        },
    )
    assert login.status_code == 200


def test_una_cuenta_suspendida_sin_verificar_no_recibe_el_rol(
    db_client: TestClient,
    sessions: sessionmaker[Session],
    migrated_db: str,
    tmp_path: Path,
) -> None:  # D92: otra persona pudo registrar ese correo con su contraseña
    register: dict[str, object] = {
        "email": ENTRY["email"],
        "password": ENTRY["password"],
        "first_name": "Otra",
        "paternal_surname": "Persona",
        "username": "otra.persona",
        "birth_date": "2000-01-31",
        "accepts_privacy_policy": True,
    }
    assert db_client.post("/api/v1/auth/register", json=register).status_code == 201
    with psycopg.connect(migrated_db) as connection:
        connection.execute(
            "UPDATE app_user SET status = 'suspended', suspended_at = now()"
        )

    result = seed_from_file(sessions, _file(tmp_path, [ENTRY]), VERSION)

    assert result is not None and result.created == []
    assert _accounts(migrated_db) == [("otra.persona", False, "suspended")]


def test_entradas_invalidas_se_saltan_sin_la_contrasena_y_nadie_pierde_el_rol(
    db_client: TestClient,
    sessions: sessionmaker[Session],
    migrated_db: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    seed_from_file(sessions, _file(tmp_path, [ENTRY]), VERSION)
    broken = {**ENTRY, "birth_date": "AAAA-MM-DD"}

    with caplog.at_level(logging.INFO, logger="app"):
        seed_from_file(sessions, _file(tmp_path, [broken]), VERSION)

    assert _accounts(migrated_db) == [("vic.admin", True, "active")]
    assert "entrada 1 (vic.admin)" in caplog.text
    assert "clave-de-prueba-larga" not in caplog.text


def test_un_archivo_que_falta_o_esta_roto_no_cambia_nada(
    db_client: TestClient,
    sessions: sessionmaker[Session],
    migrated_db: str,
    tmp_path: Path,
) -> None:
    broken = tmp_path / "roto.json"
    broken.write_text("[{", encoding="utf-8")

    assert seed_from_file(sessions, tmp_path / "no-existe.json", VERSION) is None
    assert seed_from_file(sessions, broken, VERSION) is None
    assert _accounts(migrated_db) == []


def test_sin_tablas_solo_avisa(
    sessions: sessionmaker[Session],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def no_tables(*args: object, **kwargs: object) -> None:
        raise ProgrammingError("SELECT", {}, _DbError("42P01"))

    monkeypatch.setattr(SeedSuperusers, "execute", no_tables)

    with caplog.at_level(logging.WARNING, logger="app"):
        assert seed_from_file(sessions, _file(tmp_path, [ENTRY]), VERSION) is None

    assert "alembic upgrade head" in caplog.text


def test_un_choque_al_guardar_no_aplica_nada_ni_deja_traceback(
    sessions: sessionmaker[Session],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def conflict(*args: object, **kwargs: object) -> None:
        raise UsernameTakenError

    monkeypatch.setattr(SeedSuperusers, "execute", conflict)

    with caplog.at_level(logging.ERROR, logger="app"):
        assert seed_from_file(sessions, _file(tmp_path, [ENTRY]), VERSION) is None

    assert "no se aplicó nada (UsernameTakenError)" in caplog.text
    assert "Traceback" not in caplog.text


def test_lee_un_archivo_guardado_con_bom(
    db_client: TestClient,
    sessions: sessionmaker[Session],
    migrated_db: str,
    tmp_path: Path,
) -> None:
    path = tmp_path / "superusers.json"
    path.write_text(json.dumps([ENTRY]), encoding="utf-8-sig")

    assert seed_from_file(sessions, path, VERSION) is not None
    assert _accounts(migrated_db) == [("vic.admin", True, "active")]


def test_el_comando_aplica_el_archivo(
    db_client: TestClient,
    migrated_db: str,
    database_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # En el CI no hay .env: el comando lee todo de las variables de entorno.
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("WEB_APP_ORIGIN", WEB_APP_ORIGIN)
    monkeypatch.setenv("SECRET_KEY", SECRET_KEY)
    monkeypatch.setenv("PRIVACY_POLICY_VERSION", PRIVACY_POLICY_VERSION)
    monkeypatch.setenv("SUPERUSERS_FILE", str(_file(tmp_path, [ENTRY])))

    assert seed_superusers.main() == 0

    assert _accounts(migrated_db) == [("vic.admin", True, "active")]


def test_la_api_aplica_el_archivo_al_arrancar(
    db_client: TestClient, migrated_db: str, database_url: str, tmp_path: Path
) -> None:
    settings = make_settings(database_url).model_copy(
        update={"superusers_file": str(_file(tmp_path, [ENTRY]))}
    )

    app = create_app(settings, email_sender=FakeEmailSender())
    with TestClient(app):
        pass
    app.state.sessionmaker.kw["bind"].dispose()

    assert _accounts(migrated_db) == [("vic.admin", True, "active")]
