"""Controller de albums, bajo /api/v1/albums (spec albums, A1 y A2; RF-06, RF-29).

El id de la cuenta sale siempre del token (CurrentUser): nadie puede actuar
en nombre de otra cuenta (RNF-02). Sin acceso al álbum: 404 (D60); miembro
sin permiso: 403 (D93).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.modules.albums.adapters.controllers.dependencies import UseCases
from app.modules.albums.adapters.controllers.requests import (
    AddTagRequest,
    CreateAlbumRequest,
    UpdateAlbumRequest,
)
from app.modules.albums.adapters.presenters.album_presenter import (
    present_album,
    present_album_page,
    present_album_tags,
)
from app.modules.albums.adapters.presenters.responses import (
    AlbumPageResponse,
    AlbumResponse,
    AlbumTagsResponse,
)
from app.modules.albums.entities.tag import TagName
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


_INVALID_TAG = {
    "model": ValidationErrorResponse | ErrorResponse,
    "description": "Etiqueta con formato inválido (RN-41)",
}
_CANNOT_ADD_TAG = {
    "model": ValidationErrorResponse | ErrorResponse,
    "description": (
        "Etiqueta con formato inválido (RN-41), o el álbum ya tiene 10 "
        "etiquetas (too_many_tags, RN-75)"
    ),
}


@router.post(
    "/{album_id}/tags",
    responses={
        401: _UNAUTHORIZED,
        403: _FORBIDDEN,
        404: _NOT_FOUND,
        422: _CANNOT_ADD_TAG,
    },
)
def add_album_tag(
    album_id: uuid.UUID, body: AddTagRequest, user: CurrentUser, use_cases: UseCases
) -> AlbumTagsResponse:
    """Pone una etiqueta; el dueño y los editores (HU-06, RN-05). Si ya estaba,
    no cambia nada. Hasta 10 por álbum (HU-09, RN-75). Devuelve las etiquetas
    del álbum."""
    tags = use_cases.add_album_tag().execute(user.id, album_id, body.to_tag_name())
    return present_album_tags(tags)


@router.delete(
    "/{album_id}/tags/{name}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={401: _UNAUTHORIZED, 403: _FORBIDDEN, 404: _NOT_FOUND, 422: _INVALID_TAG},
)
def remove_album_tag(
    album_id: uuid.UUID, name: str, user: CurrentUser, use_cases: UseCases
) -> Response:
    """Quita una etiqueta: el dueño, cualquiera; el editor, las suyas (HU-08,
    RN-72). Si el álbum no la tenía, 204 igual."""
    tag = TagName.parse(name)  # Mal formada: 422 invalid_tag.
    use_cases.remove_album_tag().execute(user.id, album_id, tag)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
