"""Portada del álbum, bajo /api/v1/albums/{album_id}/cover (A4a, HU-20).

Solo el dueño la cambia (RN-23); cualquier miembro la ve. Una foto de otro
álbum responde 404 (D60).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, File, Request, Response, UploadFile, status

from app.modules.albums.adapters.controllers.dependencies import (
    CurrentUser,
    UseCases,
)
from app.modules.albums.adapters.controllers.errors import (
    FORBIDDEN,
    NOT_FOUND,
    STORAGE_DOWN,
    UNAUTHORIZED,
)
from app.modules.albums.adapters.controllers.file_responses import (
    FILE_RESPONSE,
    file_response,
    read_upload,
)
from app.modules.albums.adapters.controllers.requests import SetCoverRequest
from app.modules.albums.adapters.presenters.album_presenter import present_album
from app.modules.albums.adapters.presenters.responses import AlbumResponse
from app.shared.adapters.error_presenter import ErrorResponse

cover_router = APIRouter(prefix="/api/v1/albums/{album_id}/cover", tags=["cover"])

_TOO_LARGE = {"model": ErrorResponse, "description": "Pesa más de 5 MB (RN-38)"}
_UNSUPPORTED = {
    "model": ErrorResponse,
    "description": "No es JPEG, PNG ni WebP (unsupported_photo_type, RN-37)",
}


@cover_router.put("", responses={401: UNAUTHORIZED, 403: FORBIDDEN, 404: NOT_FOUND})
def set_cover_photo(
    album_id: uuid.UUID, body: SetCoverRequest, user: CurrentUser, use_cases: UseCases
) -> AlbumResponse:
    """Una foto del álbum como portada (HU-20, RN-23)."""
    detail = use_cases.set_cover_photo().execute(user.id, album_id, body.photo_id)
    return present_album(detail)


@cover_router.put(
    "/upload",
    responses={
        401: UNAUTHORIZED,
        403: FORBIDDEN,
        404: NOT_FOUND,
        413: _TOO_LARGE,
        503: STORAGE_DOWN,
        422: _UNSUPPORTED,
    },
)
def upload_cover(
    album_id: uuid.UUID,
    file: Annotated[UploadFile, File(description="JPEG, PNG o WebP de hasta 5 MB")],
    user: CurrentUser,
    use_cases: UseCases,
) -> AlbumResponse:
    """Una imagen subida como portada; no entra a las fotos (HU-20, D98 P3)."""
    detail = use_cases.upload_cover().execute(user.id, album_id, read_upload(file))
    return present_album(detail)


@cover_router.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={401: UNAUTHORIZED, 403: FORBIDDEN, 404: NOT_FOUND},
)
def remove_cover(
    album_id: uuid.UUID, user: CurrentUser, use_cases: UseCases
) -> Response:
    """Deja el álbum sin portada (HU-20, RN-24)."""
    use_cases.remove_cover().execute(user.id, album_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@cover_router.get(
    "",
    response_class=Response,
    responses={
        200: FILE_RESPONSE,
        401: UNAUTHORIZED,
        404: NOT_FOUND,
        503: STORAGE_DOWN,
    },
)
def get_cover(
    album_id: uuid.UUID, request: Request, user: CurrentUser, use_cases: UseCases
) -> Response:
    """Los bytes de la portada; 404 si el álbum no tiene (HU-20)."""
    return file_response(request, use_cases.get_cover().execute(user.id, album_id))
