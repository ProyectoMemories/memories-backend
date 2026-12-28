"""Una página del recuerdo como respuesta HTTP, como las fotos (D98)."""

import hashlib

from fastapi import Request, Response, status

from app.modules.memories.use_cases.page_ports import StoredPage

_CACHE_CONTROL = "private, max-age=3600"


def page_response(request: Request, page: StoredPage) -> Response:
    """Como las fotos (D98): una hora en la caché privada y un ETag del
    contenido. Una página nunca cambia (RN-58)."""
    etag = f'"{hashlib.sha256(page.data).hexdigest()[:32]}"'
    headers = {
        "Cache-Control": _CACHE_CONTROL,
        "ETag": etag,
        "X-Content-Type-Options": "nosniff",
    }
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    return Response(page.data, media_type=page.content_type, headers=headers)
