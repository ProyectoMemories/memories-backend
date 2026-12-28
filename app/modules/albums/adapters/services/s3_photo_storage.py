"""Almacenamiento de fotos en S3 (D46, D63), sobre el bucket compartido."""

from collections.abc import Iterable, Iterator
from datetime import datetime

from app.modules.albums.use_cases.photo_ports import StorageError, StoredFile
from app.shared.adapters.s3_bucket import S3Bucket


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
        self._bucket = S3Bucket(
            bucket=bucket,
            endpoint_url=endpoint_url,
            region=region,
            access_key_id=access_key_id,
            secret_access_key=secret_access_key,
            error=StorageError,
        )

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self._bucket.put(key, data, content_type)

    def get(self, key: str) -> StoredFile:
        return StoredFile(*self._bucket.get(key))

    def delete(self, keys: Iterable[str]) -> None:
        self._bucket.delete(keys)

    def keys_older_than(self, prefix: str, before: datetime) -> Iterator[str]:
        return self._bucket.keys_older_than(prefix, before)
