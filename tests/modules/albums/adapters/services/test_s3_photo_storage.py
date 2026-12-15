"""S3PhotoStorage contra el MinIO del Docker (D63).

Usa un bucket de pruebas propio y una carpeta nueva en cada test: nunca toca
el bucket de desarrollo.
"""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest

from app.modules.albums.adapters.services.s3_photo_storage import S3PhotoStorage
from app.modules.albums.use_cases.photo_ports import StorageError
from tests.conftest import S3TestConfig


@pytest.fixture
def prefix(s3_storage: S3PhotoStorage) -> Iterator[str]:
    folder = f"tests/{uuid.uuid4()}/"
    yield folder
    s3_storage.delete(
        s3_storage.keys_older_than(folder, datetime.now(UTC) + timedelta(1))
    )


def test_guarda_lee_y_borra(s3_storage: S3PhotoStorage, prefix: str) -> None:
    key = f"{prefix}foto"
    s3_storage.put(key, b"bytes de la foto", "image/jpeg")

    stored = s3_storage.get(key)
    assert (stored.data, stored.content_type) == (b"bytes de la foto", "image/jpeg")

    s3_storage.delete([key])
    with pytest.raises(StorageError):
        s3_storage.get(key)


def test_borrar_lo_que_no_existe_no_falla(
    s3_storage: S3PhotoStorage, prefix: str
) -> None:
    s3_storage.delete([f"{prefix}nunca-existio"])
    s3_storage.delete([])


def test_lista_solo_lo_anterior_a_la_fecha_y_bajo_la_carpeta(
    s3_storage: S3PhotoStorage, prefix: str
) -> None:
    s3_storage.put(f"{prefix}a", b"a", "image/png")
    s3_storage.put(f"{prefix}b", b"b", "image/png")
    later = datetime.now(UTC) + timedelta(minutes=5)

    assert sorted(s3_storage.keys_older_than(prefix, later)) == [
        f"{prefix}a",
        f"{prefix}b",
    ]
    earlier = datetime.now(UTC) - timedelta(minutes=5)
    assert list(s3_storage.keys_older_than(prefix, earlier)) == []


def test_un_s3_que_no_responde_es_storage_error(s3_settings: S3TestConfig) -> None:
    down = S3PhotoStorage(
        bucket=s3_settings.bucket,
        endpoint_url="http://127.0.0.1:9",  # puerto cerrado
        region="us-east-1",
        access_key_id="x",
        secret_access_key="y",
    )
    with pytest.raises(StorageError):
        down.put("tests/x", b"x", "image/png")
