"""Almacenamiento de fotos en S3 con boto3 (D46, D63).

Solo usa la API S3 estándar: MinIO en local y cualquier S3 después,
cambiando solo las variables de entorno (RNF-09).
"""

from collections.abc import Iterable, Iterator
from datetime import datetime
from itertools import batched
from typing import TYPE_CHECKING

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.modules.albums.use_cases.photo_ports import StorageError, StoredFile

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client

# S3 borra hasta 1000 claves por pedido.
_DELETE_BATCH = 1000
_ERRORS = (BotoCoreError, ClientError)


class S3PhotoStorage:
    """Cumple PhotoStorage."""

    def __init__(
        self,
        *,
        bucket: str,
        endpoint_url: str | None,
        region: str,
        access_key_id: str,
        secret_access_key: str,
    ) -> None:
        self._bucket = bucket
        self._client: S3Client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            region_name=region,
            aws_access_key_id=access_key_id or None,
            aws_secret_access_key=secret_access_key or None,
            config=Config(
                # MinIO necesita rutas (bucket en la ruta, no en el dominio).
                s3={"addressing_style": "path"},
                connect_timeout=5,
                read_timeout=30,
                retries={"max_attempts": 3, "mode": "standard"},
            ),
        )

    def put(self, key: str, data: bytes, content_type: str) -> None:
        try:
            self._client.put_object(
                Bucket=self._bucket, Key=key, Body=data, ContentType=content_type
            )
        except _ERRORS as error:
            raise StorageError(f"no se guardó {key}") from error

    def get(self, key: str) -> StoredFile:
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
            return StoredFile(response["Body"].read(), response["ContentType"])
        except _ERRORS as error:
            raise StorageError(f"no se leyó {key}") from error

    def delete(self, keys: Iterable[str]) -> None:
        try:
            for batch in batched(keys, _DELETE_BATCH):
                response = self._client.delete_objects(
                    Bucket=self._bucket,
                    Delete={"Objects": [{"Key": key} for key in batch], "Quiet": True},
                )
                # Quiet: S3 solo devuelve las que fallaron.
                if response.get("Errors"):
                    raise StorageError("S3 no borró algunos archivos")
        except _ERRORS as error:
            raise StorageError("no se borraron los archivos") from error

    def keys_older_than(self, prefix: str, before: datetime) -> Iterator[str]:
        try:
            pages = self._client.get_paginator("list_objects_v2").paginate(
                Bucket=self._bucket, Prefix=prefix
            )
            for page in pages:
                for item in page.get("Contents", []):
                    if item["LastModified"] < before:
                        yield item["Key"]
        except _ERRORS as error:
            raise StorageError(f"no se listó {prefix}") from error
