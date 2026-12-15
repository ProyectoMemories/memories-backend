"""Archivos de fotos y portadas como respuesta HTTP (D98, P1).

La API entrega los bytes: el navegador y la app los guardan una hora en su
caché privada. El ETag sale del contenido, así una portada nueva nunca se
confunde con la anterior.
"""

import hashlib

from fastapi import Request, Response, UploadFile, status

from app.modules.albums.entities.photo import MAX_PHOTO_BYTES
from app.modules.albums.use_cases.photo_ports import StoredFile

_CACHE_CONTROL = "private, max-age=3600"

FILE_RESPONSE = {
    "content": {"image/jpeg": {}, "image/png": {}, "image/webp": {}},
    "description": "Los bytes de la imagen",
}


def read_upload(file: UploadFile) -> bytes:
    """Hasta 5 MB y un byte: si sobra, el caso de uso responde 413 (RN-38)."""
    return file.file.read(MAX_PHOTO_BYTES + 1)


def file_response(request: Request, stored: StoredFile) -> Response:
    etag = f'"{hashlib.sha256(stored.data).hexdigest()[:32]}"'
    # nosniff: el navegador usa el tipo que revisó la API, nunca adivina otro.
    headers = {
        "Cache-Control": _CACHE_CONTROL,
        "ETag": etag,
        "X-Content-Type-Options": "nosniff",
    }
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    return Response(stored.data, media_type=stored.content_type, headers=headers)
