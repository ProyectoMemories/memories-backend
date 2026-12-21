"""Fotos del álbum, bajo /api/v1/albums/{album_id}/photos.

A4a (HU-17 a HU-19), A4b (HU-22, HU-23 y HU-25: el lugar y editar) y A4e
(HU-31 y HU-33: el orden).

Endpoints `def`: boto3 y Pillow son síncronos y FastAPI los corre en su grupo
de hilos. Sin acceso al álbum o foto de otro álbum: 404 (D60); miembro sin
permiso: 403 (D93).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Form, Query, Request, Response, status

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
)
from app.modules.albums.adapters.controllers.photo_requests import (
    ArrangePhotosRequest,
    PhotoForm,
    UpdatePhotoRequest,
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
        "No es JPEG, PNG ni WebP (unsupported_photo_type, RN-37), la fecha no "
        "es válida (invalid_photo_date, RN-55) o el lugar está a medias o fuera "
        "de rango (invalid_location, RN-84)"
    ),
}
_INVALID_CHANGE = {
    "model": ValidationErrorResponse | ErrorResponse,
    "description": (
        "La fecha no es válida o llegó a medias (invalid_photo_date, RN-55) o el "
        "lugar está a medias o fuera de rango (invalid_location, RN-84)"
    ),
}
_ORDER_CHANGED = {
    "model": ErrorResponse,
    "description": (
        "photo_order_changed: alguien guardó otro orden; pide la primera página"
    ),
}
_ORDER_OUTDATED = {
    "model": ErrorResponse,
    "description": (
        "photo_order_outdated: la lista no trae exactamente las fotos del álbum"
    ),
}
_INVALID_ORDER = {
    "model": ValidationErrorResponse | ErrorResponse,
    "description": "Hay una foto repetida (invalid_photo_order, RN-88)",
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
    form: Annotated[PhotoForm, Form(media_type="multipart/form-data")],
    user: CurrentUser,
    use_cases: UseCases,
) -> PhotoResponse:
    """Sube una foto, con lugar si se quiere; el dueño y los editores (HU-17,
    HU-22, RN-05)."""
    new = form.to_new_photo()
    return present_photo(use_cases.upload_photo().execute(user.id, album_id, new))


@photos_router.get(
    "",
    responses={
        400: _INVALID_CURSOR,
        401: UNAUTHORIZED,
        404: NOT_FOUND,
        409: _ORDER_CHANGED,
    },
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
    """En el orden del álbum (por posición, D104), de 30 en 30 (HU-18, HU-30)."""
    after = decode_cursor(cursor)
    page = use_cases.list_photos().execute(user.id, album_id, after)
    return present_photo_page(page)


@photos_router.put(
    "/order",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        401: UNAUTHORIZED,
        403: FORBIDDEN,
        404: NOT_FOUND,
        409: _ORDER_OUTDATED,
        422: _INVALID_ORDER,
    },
)
def arrange_photos(
    album_id: uuid.UUID,
    body: ArrangePhotosRequest,
    user: CurrentUser,
    use_cases: UseCases,
) -> Response:
    """Guarda el orden de las fotos (HU-31, RN-88): el dueño y los editores,
    igual (D104). Las páginas pedidas antes dan 409 `photo_order_changed`."""
    use_cases.arrange_photos().execute(user.id, album_id, body.photo_ids)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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


@photos_router.patch(
    "/{photo_id}",
    responses={401: UNAUTHORIZED, 403: FORBIDDEN, 404: NOT_FOUND, 422: _INVALID_CHANGE},
)
def update_photo(
    album_id: uuid.UUID,
    photo_id: uuid.UUID,
    body: UpdatePhotoRequest,
    user: CurrentUser,
    use_cases: UseCases,
) -> PhotoResponse:
    """Cambia la fecha, el lugar o los dos; quien la subió o el dueño (HU-25,
    RN-83). Lo que no se manda no cambia."""
    changes = body.to_changes()
    view = use_cases.update_photo().execute(user.id, album_id, photo_id, changes)
    return present_photo(view)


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
