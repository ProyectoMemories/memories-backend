"""Purga de cuentas eliminadas contra PostgreSQL (U4, RN-14, RN-15, D89)."""

import asyncio
import logging
from collections.abc import Iterator
from contextlib import suppress

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.modules.auth.frameworks import account_purge, purge_accounts
from app.modules.auth.frameworks.account_purge import purge_once, purge_periodically
from app.shared.frameworks.database import create_sessionmaker
from tests.conftest import FakeEmailSender
from tests.modules.users.adapters.controllers.accounts import (
    PASSWORD,
    bearer,
    register_and_log_in,
)

DELETE = "/api/v1/auth/account/delete"


@pytest.fixture
def sessions(database_url: str) -> Iterator[sessionmaker[Session]]:
    made = create_sessionmaker(database_url)
    yield made
    made.kw["bind"].dispose()


def _delete_ana(api: TestClient, outbox: FakeEmailSender, migrated_db: str) -> None:
    """Ana pide eliminar su cuenta y se la pasa a hace 31 días."""
    ana = register_and_log_in(api, outbox, "ana.rios", "Ana")
    body = {"current_password": PASSWORD}
    assert api.post(DELETE, headers=bearer(ana), json=body).status_code == 204
    with psycopg.connect(migrated_db, autocommit=True) as connection:
        connection.execute(
            "UPDATE app_user SET deletion_requested_at = now() - interval '31 days'"
            " WHERE username = 'ana.rios'"
        )


def _usernames(migrated_db: str) -> list[str]:
    with psycopg.connect(migrated_db) as connection:
        rows = connection.execute("SELECT username FROM app_user ORDER BY 1")
        return [row[0] for row in rows]


def test_purge_once_borra_la_vencida_y_deja_las_demas(
    db_client: TestClient,
    outbox: FakeEmailSender,
    migrated_db: str,
    sessions: sessionmaker[Session],
) -> None:
    register_and_log_in(db_client, outbox, "luis.paz", "Luis")
    _delete_ana(db_client, outbox, migrated_db)

    assert purge_once(sessions) == 1

    assert _usernames(migrated_db) == ["luis.paz"]


def test_despues_de_la_purga_se_puede_registrar_con_su_usuario(
    db_client: TestClient,
    outbox: FakeEmailSender,
    migrated_db: str,
    sessions: sessionmaker[Session],
) -> None:
    _delete_ana(db_client, outbox, migrated_db)
    purge_once(sessions)

    register_and_log_in(db_client, outbox, "ana.rios", "Ana")

    assert _usernames(migrated_db) == ["ana.rios"]


def test_la_purga_periodica_corre_al_arrancar(
    db_client: TestClient,
    outbox: FakeEmailSender,
    migrated_db: str,
    sessions: sessionmaker[Session],
) -> None:
    _delete_ana(db_client, outbox, migrated_db)

    async def run_first_round() -> None:
        task = asyncio.create_task(purge_periodically(sessions, interval_minutes=60))
        for _ in range(100):
            await asyncio.sleep(0.05)
            if not _usernames(migrated_db):
                break
        task.cancel()

    asyncio.run(run_first_round())

    assert _usernames(migrated_db) == []


def test_el_comando_corre_la_purga(
    db_client: TestClient,
    outbox: FakeEmailSender,
    migrated_db: str,
    database_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _delete_ana(db_client, outbox, migrated_db)
    monkeypatch.setenv("DATABASE_URL", database_url)

    assert purge_accounts.main() == 1

    assert _usernames(migrated_db) == []


def test_un_fallo_no_detiene_la_purga_periodica(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """La base caída en una vuelta se registra y la siguiente vuelta corre."""
    rounds: list[str] = []

    def flaky_purge(sessions: object) -> int:
        rounds.append("vuelta")
        if len(rounds) == 1:
            raise RuntimeError("base caída")
        return 0

    monkeypatch.setattr(account_purge, "purge_once", flaky_purge)

    async def run() -> None:
        # Intervalo 0: las vueltas siguen sin esperar, para la prueba.
        task = asyncio.create_task(
            account_purge.purge_periodically(object(), interval_minutes=0)  # type: ignore[arg-type]
        )
        for _ in range(100):
            await asyncio.sleep(0.01)
            if len(rounds) >= 2:
                break
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        assert task.cancelled()

    with caplog.at_level(logging.ERROR, logger="app"):
        asyncio.run(run())

    assert len(rounds) >= 2
    assert "La purga de cuentas eliminadas falló" in caplog.text
