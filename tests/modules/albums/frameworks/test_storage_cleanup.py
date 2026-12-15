"""Limpieza de archivos de fotos contra PostgreSQL y MinIO (A4a, HU-21, D98)."""

import asyncio
import logging
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.modules.albums.adapters.services.s3_photo_storage import S3PhotoStorage
from app.modules.albums.frameworks import clean_up_storage, storage_cleanup
from app.modules.albums.frameworks.storage_cleanup import (
    clean_up_once,
    clean_up_periodically,
)
from app.modules.albums.use_cases.photo_ports import StoredFile
from app.shared.frameworks.database import create_sessionmaker
from tests.conftest import FakeEmailSender
from tests.modules.albums.use_cases.photo_fakes import FakePhotoStorage
from tests.modules.users.adapters.controllers.accounts import (
    bearer,
    register_and_log_in,
)


def _in_two_hours() -> datetime:
    return datetime.now(UTC) + timedelta(hours=2)


@pytest.fixture
def sessions(database_url: str) -> Iterator[sessionmaker[Session]]:
    made = create_sessionmaker(database_url)
    yield made
    made.kw["bind"].dispose()


@pytest.fixture
def album_id(db_client: TestClient, outbox: FakeEmailSender) -> str:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    body = {"name": "Cusco", "base_category": "travel"}
    response = db_client.post("/api/v1/albums", headers=bearer(ana), json=body)
    assert response.status_code == 201
    created: str = response.json()["id"]
    return created


def test_borra_en_minio_lo_que_no_esta_en_la_base(
    album_id: str,
    migrated_db: str,
    sessions: sessionmaker[Session],
    s3_storage: S3PhotoStorage,
) -> None:
    cover_key = f"albums/{album_id}/cover/{uuid.uuid4()}"
    orphan = f"albums/{album_id}/photos/{uuid.uuid4()}"
    with psycopg.connect(migrated_db, autocommit=True) as connection:
        connection.execute(
            "UPDATE album SET cover_upload_key = %s WHERE id = %s",
            (cover_key, album_id),
        )
    for key in (cover_key, orphan):
        s3_storage.put(key, b"bytes", "image/jpeg")

    try:
        # Una hora y más después de subirlos (D98).
        assert clean_up_once(sessions, s3_storage, _in_two_hours) >= 1
        assert s3_storage.get(cover_key).data == b"bytes"
        assert list(s3_storage.keys_older_than(orphan, _in_two_hours())) == []
    finally:
        s3_storage.delete([cover_key, orphan])


def test_la_tarea_periodica_registra_el_fallo_y_sigue(
    sessions: sessionmaker[Session], caplog: pytest.LogCaptureFixture
) -> None:
    storage = FakePhotoStorage()
    storage.failing = True

    async def one_round() -> None:
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(clean_up_periodically(sessions, storage, 1), 1)

    with caplog.at_level(logging.ERROR, logger=storage_cleanup.__name__):
        asyncio.run(one_round())

    assert "La limpieza de archivos de fotos falló" in caplog.text


def test_el_comando_lee_la_configuracion_y_limpia(
    monkeypatch: pytest.MonkeyPatch, database_url: str, migrated_db: str
) -> None:
    storage = FakePhotoStorage()
    old = datetime.now(UTC) - timedelta(hours=2)
    storage.files["albums/x/photos/huerfana"] = (StoredFile(b"x", "image/png"), old)
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setattr(clean_up_storage, "build_photo_storage", lambda _: storage)

    assert clean_up_storage.main() == 1
    assert storage.files == {}
