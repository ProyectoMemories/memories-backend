"""Controller de albums, bajo /api/v1/albums (spec albums, A1, RF-06).

El id de la cuenta sale siempre del token (CurrentUser): nadie puede actuar
en nombre de otra cuenta (RNF-02). Sin acceso al álbum: 404 (D60); miembro
sin permiso: 403 (D93).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.modules.albums.adapters.controllers.dependencies import UseCases
from app.modules.albums.adapters.controllers.requests import (
    CreateAlbumRequest,
    UpdateAlbumRequest,
)
from app.modules.albums.adapters.presenters.album_presenter import (
    present_album,
    present_album_page,
)
from app.modules.albums.adapters.presenters.responses import (
    AlbumPageResponse,
    AlbumResponse,
)
from app.modules.albums.use_cases.list_my_albums import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
)
from app.modules.auth.adapters.controllers.dependencies import CurrentUser
from app.shared.adapters.error_presenter import ErrorResponse, ValidationErrorResponse

router = APIRouter(prefix="/api/v1/albums", tags=["albums"])

_UNAUTHORIZED = {"model": ErrorResponse, "description": "Sin sesión válida"}
_NOT_FOUND = {
    "model": ErrorResponse,
    "description": "El álbum no existe o no tienes acceso (D60)",
}
_FORBIDDEN = {
    "model": ErrorResponse,
    "description": "Eres miembro, pero tu rol no lo permite (RN-05, D93)",
}
_NAME_TAKEN = {
    "model": ErrorResponse,
    "description": "Ya tienes un álbum con ese nombre (RN-21)",
}
_INVALID = {
    "model": ValidationErrorResponse | ErrorResponse,
    "description": "Datos inválidos (validation_error o invalid_album_dates)",
}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={401: _UNAUTHORIZED, 409: _NAME_TAKEN, 422: _INVALID},
)
def create_album(
    body: CreateAlbumRequest, user: CurrentUser, use_cases: UseCases
) -> AlbumResponse:
    """Crea un álbum; quien lo crea es su dueño (HU-01, RN-03)."""
    access = use_cases.create_album().execute(user.id, body.to_new_album())
    return present_album(access)


@router.get("", responses={401: _UNAUTHORIZED})
def list_my_albums(
    user: CurrentUser,
    use_cases: UseCases,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    cursor: Annotated[
        uuid.UUID | None, Query(description="next_cursor de la página anterior.")
    ] = None,
) -> AlbumPageResponse:
    """Mis álbumes, del más nuevo al más antiguo (HU-02)."""
    page = use_cases.list_my_albums().execute(user.id, limit, cursor)
    return present_album_page(page)


@router.get("/{album_id}", responses={401: _UNAUTHORIZED, 404: _NOT_FOUND})
def get_album(
    album_id: uuid.UUID, user: CurrentUser, use_cases: UseCases
) -> AlbumResponse:
    """Un álbum mío o del que soy miembro (HU-03)."""
    return present_album(use_cases.get_album().execute(user.id, album_id))


@router.patch(
    "/{album_id}",
    responses={
        401: _UNAUTHORIZED,
        403: _FORBIDDEN,
        404: _NOT_FOUND,
        409: _NAME_TAKEN,
        422: _INVALID,
    },
)
def update_album(
    album_id: uuid.UUID,
    body: UpdateAlbumRequest,
    user: CurrentUser,
    use_cases: UseCases,
) -> AlbumResponse:
    """Cambia los datos que lleguen; solo el dueño (HU-04, RN-05)."""
    access = use_cases.update_album().execute(user.id, album_id, body.to_changes())
    return present_album(access)


@router.delete(
    "/{album_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={401: _UNAUTHORIZED, 403: _FORBIDDEN, 404: _NOT_FOUND},
)
def delete_album(
    album_id: uuid.UUID, user: CurrentUser, use_cases: UseCases
) -> Response:
    """Borra el álbum con todo su contenido; solo el dueño (HU-05, RN-26)."""
    use_cases.delete_album().execute(user.id, album_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
