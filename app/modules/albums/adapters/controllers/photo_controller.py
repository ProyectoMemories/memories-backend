"""Fotos del álbum, bajo /api/v1/albums/{album_id}/photos (A4a, HU-17 a HU-19).

Endpoints `def`: boto3 y Pillow son síncronos y FastAPI los corre en su grupo
de hilos. Sin acceso al álbum o foto de otro álbum: 404 (D60); miembro sin
permiso: 403 (D93).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, Query, Request, Response, UploadFile, status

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
from app.modules.albums.adapters.presenters.photo_cursor import decode_cursor
from app.modules.albums.adapters.presenters.photo_presenter import (
    present_photo,
    present_photo_page,
)
from app.modules.albums.adapters.presenters.photo_responses import (
    PhotoPageResponse,
    PhotoResponse,
)
from app.modules.albums.use_cases.album_photos import NewPhoto
from app.shared.adapters.error_presenter import ErrorResponse, ValidationErrorResponse

photos_router = APIRouter(prefix="/api/v1/albums/{album_id}/photos", tags=["photos"])

_TOO_LARGE = {"model": ErrorResponse, "description": "Pesa más de 5 MB (RN-38)"}
_INVALID_CURSOR = {
    "model": ErrorResponse,
    "description": "invalid_cursor: el cursor no es uno que haya dado la API",
}
_INVALID_PHOTO = {
    "model": ValidationErrorResponse | ErrorResponse,
    "description": (
        "No es JPEG, PNG ni WebP (unsupported_photo_type, RN-37) o la fecha no "
        "es válida (invalid_photo_date, RN-55)"
    ),
}


@photos_router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={
        401: UNAUTHORIZED,
        403: FORBIDDEN,
        404: NOT_FOUND,
        413: _TOO_LARGE,
        503: STORAGE_DOWN,
        422: _INVALID_PHOTO,
    },
)
def upload_photo(
    album_id: uuid.UUID,
    file: Annotated[UploadFile, File(description="JPEG, PNG o WebP de hasta 5 MB")],
    year: Annotated[int, Form()],
    month: Annotated[int, Form(description="1 a 12")],
    user: CurrentUser,
    use_cases: UseCases,
    day: Annotated[int | None, Form(description="Opcional (RN-55)")] = None,
) -> PhotoResponse:
    """Sube una foto; el dueño y los editores (HU-17, RN-05)."""
    new = NewPhoto(read_upload(file), year, month, day)
    return present_photo(use_cases.upload_photo().execute(user.id, album_id, new))


@photos_router.get(
    "", responses={400: _INVALID_CURSOR, 401: UNAUTHORIZED, 404: NOT_FOUND}
)
def list_photos(
    album_id: uuid.UUID,
    user: CurrentUser,
    use_cases: UseCases,
    cursor: Annotated[
        str | None,
        Query(max_length=200, description="next_cursor de la página anterior."),
    ] = None,
) -> PhotoPageResponse:
    """De la más reciente a la más antigua por su fecha, de 30 en 30 (HU-18)."""
    after = decode_cursor(cursor)
    page = use_cases.list_photos().execute(user.id, album_id, after)
    return present_photo_page(page)


@photos_router.get(
    "/{photo_id}/file",
    response_class=Response,
    responses={
        200: FILE_RESPONSE,
        401: UNAUTHORIZED,
        404: NOT_FOUND,
        503: STORAGE_DOWN,
    },
)
def get_photo_file(
    album_id: uuid.UUID,
    photo_id: uuid.UUID,
    request: Request,
    user: CurrentUser,
    use_cases: UseCases,
) -> Response:
    """La foto original (HU-18)."""
    stored = use_cases.get_photo_file().execute(user.id, album_id, photo_id)
    return file_response(request, stored)


@photos_router.get(
    "/{photo_id}/thumbnail",
    response_class=Response,
    responses={
        200: FILE_RESPONSE,
        401: UNAUTHORIZED,
        404: NOT_FOUND,
        503: STORAGE_DOWN,
    },
)
def get_photo_thumbnail(
    album_id: uuid.UUID,
    photo_id: uuid.UUID,
    request: Request,
    user: CurrentUser,
    use_cases: UseCases,
) -> Response:
    """La miniatura JPEG de 480 px (HU-18, D98)."""
    stored = use_cases.get_photo_file().execute(
        user.id, album_id, photo_id, thumbnail=True
    )
    return file_response(request, stored)


@photos_router.delete(
    "/{photo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={401: UNAUTHORIZED, 403: FORBIDDEN, 404: NOT_FOUND},
)
def delete_photo(
    album_id: uuid.UUID, photo_id: uuid.UUID, user: CurrentUser, use_cases: UseCases
) -> Response:
    """Borra la foto; quien la subió o el dueño (HU-19, RN-54)."""
    use_cases.delete_photo().execute(user.id, album_id, photo_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
