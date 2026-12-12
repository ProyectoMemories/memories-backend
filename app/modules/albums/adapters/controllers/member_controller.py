"""Miembros del álbum, bajo /api/v1/albums (A3b: HU-13 a HU-16; D96).

Sin acceso al álbum: 404 (D60); miembro sin permiso: 403 (D93).
"""

import uuid

from fastapi import APIRouter, Response, status

from app.modules.albums.adapters.controllers.dependencies import (
    CurrentUser,
    UseCases,
)
from app.modules.albums.adapters.controllers.invitation_requests import (
    MemberRoleRequest,
)
from app.modules.albums.adapters.presenters.member_presenter import (
    MemberListResponse,
    MemberResponse,
    present_member,
    present_members,
)
from app.shared.adapters.error_presenter import ErrorResponse, ValidationErrorResponse

members_router = APIRouter(prefix="/api/v1/albums", tags=["albums"])

_UNAUTHORIZED = {"model": ErrorResponse, "description": "Sin sesión válida"}
_NOT_FOUND = {
    "model": ErrorResponse,
    "description": "El álbum no existe o no tienes acceso (D60)",
}
_ONLY_OWNER = {
    "model": ErrorResponse,
    "description": "Eres miembro, pero solo el dueño puede (RN-05, D93)",
}
_OWNER_CANNOT_LEAVE = {
    "model": ErrorResponse,
    "description": "owner_cannot_leave: el dueño no sale, puede borrarlo (RN-70)",
}


@members_router.get(
    "/{album_id}/members",
    responses={401: _UNAUTHORIZED, 404: _NOT_FOUND},
)
def list_members(
    album_id: uuid.UUID, user: CurrentUser, use_cases: UseCases
) -> MemberListResponse:
    """Quiénes están en el álbum, sin correos; cualquier miembro (HU-13, RN-78)."""
    return present_members(use_cases.list_members().execute(user.id, album_id))


# Antes que /members/{user_id}, para que el OpenAPI lo muestre aparte.
@members_router.delete(
    "/{album_id}/members/me",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={401: _UNAUTHORIZED, 404: _NOT_FOUND, 422: _OWNER_CANNOT_LEAVE},
)
def leave_album(
    album_id: uuid.UUID, user: CurrentUser, use_cases: UseCases
) -> Response:
    """Sale del álbum un editor o lector; lo que subió se queda y el dueño
    recibe un correo (HU-16, RN-70)."""
    use_cases.leave_album().execute(user.id, album_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@members_router.patch(
    "/{album_id}/members/{user_id}",
    responses={
        401: _UNAUTHORIZED,
        403: _ONLY_OWNER,
        404: {
            "model": ErrorResponse,
            "description": "not_found (D60) o member_not_found",
        },
        422: {
            "model": ValidationErrorResponse | ErrorResponse,
            "description": "Rol inválido u owner_role_fixed (RN-03)",
        },
    },
)
def change_member_role(
    album_id: uuid.UUID,
    user_id: uuid.UUID,
    body: MemberRoleRequest,
    user: CurrentUser,
    use_cases: UseCases,
) -> MemberResponse:
    """Cambia el rol de un miembro entre editor y lector; solo el dueño (HU-14,
    RN-69)."""
    member = use_cases.change_member_role().execute(
        user.id, album_id, user_id, body.album_role()
    )
    return present_member(member)


@members_router.delete(
    "/{album_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        401: _UNAUTHORIZED,
        403: _ONLY_OWNER,
        404: _NOT_FOUND,
        422: _OWNER_CANNOT_LEAVE,
    },
)
def remove_member(
    album_id: uuid.UUID, user_id: uuid.UUID, user: CurrentUser, use_cases: UseCases
) -> Response:
    """Saca a un miembro; pierde todo acceso y lo que subió se queda. Si ya no
    era miembro, 204 igual (HU-15, RN-27)."""
    use_cases.remove_member().execute(user.id, album_id, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
