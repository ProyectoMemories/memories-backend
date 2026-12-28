"""Las páginas de los recuerdos en S3 (D46, D63), sobre el bucket compartido
y bajo `memories/` (design §4)."""

from collections.abc import Iterable, Iterator
from datetime import datetime

from app.modules.memories.use_cases.page_ports import (
    PageStorageError,
    StoredPage,
)
from app.shared.adapters.s3_bucket import S3Bucket

PAGE_CONTENT_TYPE = "image/jpeg"  # toda página y miniatura es JPEG (P2)


class S3PageStorage:
    """Cumple PageStorage."""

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
            error=PageStorageError,
        )

    def put(self, key: str, data: bytes) -> None:
        self._bucket.put(key, data, PAGE_CONTENT_TYPE)

    def get(self, key: str) -> StoredPage:
        return StoredPage(*self._bucket.get(key))

    def delete(self, keys: Iterable[str]) -> None:
        self._bucket.delete(keys)

    def keys_older_than(self, prefix: str, before: datetime) -> Iterator[str]:
        return self._bucket.keys_older_than(prefix, before)
