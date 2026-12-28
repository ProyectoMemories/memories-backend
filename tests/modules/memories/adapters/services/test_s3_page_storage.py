"""S3PageStorage contra el MinIO del Docker (D63), en el bucket de pruebas."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.modules.memories.adapters.services.s3_page_storage import S3PageStorage
from app.modules.memories.use_cases.page_ports import (
    PageStorageError,
)
from tests.conftest import S3TestConfig


@pytest.fixture
def storage(s3_settings: S3TestConfig, s3_storage: object) -> S3PageStorage:
    # s3_storage deja creado el bucket de pruebas.
    return S3PageStorage(
        bucket=s3_settings.bucket,
        endpoint_url=s3_settings.endpoint_url,
        region="us-east-1",
        access_key_id=s3_settings.access_key_id,
        secret_access_key=s3_settings.secret_access_key,
    )


def test_guarda_como_jpeg_lista_y_borra(storage: S3PageStorage) -> None:
    key = f"tests/{uuid.uuid4()}/pagina"
    storage.put(key, b"jpeg")

    assert storage.get(key).content_type == "image/jpeg"
    later = datetime.now(UTC) + timedelta(minutes=5)
    assert list(storage.keys_older_than(key, later)) == [key]

    storage.delete([key])
    with pytest.raises(PageStorageError):
        storage.get(key)


def test_un_s3_que_no_responde_es_page_storage_error(
    s3_settings: S3TestConfig,
) -> None:
    down = S3PageStorage(
        bucket=s3_settings.bucket,
        endpoint_url="http://127.0.0.1:9",  # puerto cerrado
        region="us-east-1",
        access_key_id="x",
        secret_access_key="y",
    )
    with pytest.raises(PageStorageError):
        down.put("tests/x", b"x")
