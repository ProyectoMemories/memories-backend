"""Invitaciones al álbum, bajo /api/v1/albums (A3: HU-10 a HU-12; D96).

El id y el correo de la cuenta salen del token (CurrentUser). Sin acceso al
álbum: 404 (D60); miembro sin permiso: 403 (D93).
"""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request, Response, status

from app.modules.albums.adapters.controllers.dependencies import (
    CurrentUser,
    UseCases,
)
from app.modules.albums.adapters.controllers.invitation_requests import (
    InvitationTokenRequest,
    InviteRequest,
)
from app.modules.albums.adapters.presenters.invitation_presenter import (
    present_invitation,
    present_invitations,
    present_joined,
    present_preview,
)
from app.modules.albums.adapters.presenters.invitation_responses import (
    InvitationListResponse,
    InvitationPreviewResponse,
    InvitationResponse,
    JoinedAlbumResponse,
)
from app.shared.adapters.error_presenter import ErrorResponse, ValidationErrorResponse
from app.shared.adapters.rate_limit import check_rate_limit

invitations_router = APIRouter(prefix="/api/v1/albums", tags=["albums"])

_UNAUTHORIZED = {"model": ErrorResponse, "description": "Sin sesión válida"}
_NOT_FOUND = {
    "model": ErrorResponse,
    "description": "El álbum no existe o no tienes acceso (D60)",
}
_ONLY_OWNER = {
    "model": ErrorResponse,
    "description": "Eres miembro, pero solo el dueño puede (RN-05, D93)",
}
_TOKEN_ERRORS: dict[int | str, dict[str, Any]] = {
    400: {"model": ErrorResponse, "description": "invitation_expired (RN-28)"},
    401: _UNAUTHORIZED,
    403: {
        "model": ErrorResponse,
        "description": "invitation_for_another_account (RN-76)",
    },
    404: {
        "model": ErrorResponse,
        "description": "invitation_not_found: no existe, ya se usó o se anuló",
    },
}


def _limit_invitations(request: Request, user: CurrentUser) -> None:
    """10 invitaciones por minuto por cuenta (D96)."""
    check_rate_limit(
        request.app.state.invitation_rate_limiter, f"album_invite:{user.id}"
    )


@invitations_router.post(
    "/invitations/preview",
    responses=_TOKEN_ERRORS,
)
def preview_invitation(
    body: InvitationTokenRequest, user: CurrentUser, use_cases: UseCases
) -> InvitationPreviewResponse:
    """Muestra a qué álbum invita el enlace, quién y con qué rol (HU-12)."""
    preview = use_cases.preview_invitation().execute(user.email, body.token)
    return present_preview(preview)


@invitations_router.post(
    "/invitations/accept",
    responses=_TOKEN_ERRORS,
)
def accept_invitation(
    body: InvitationTokenRequest, user: CurrentUser, use_cases: UseCases
) -> JoinedAlbumResponse:
    """Entra al álbum con el rol de la invitación y avisa al dueño (HU-12)."""
    joined = use_cases.accept_invitation().execute(user.id, user.email, body.token)
    return present_joined(joined)


@invitations_router.post(
    "/{album_id}/invitations",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_limit_invitations)],
    responses={
        401: _UNAUTHORIZED,
        403: _ONLY_OWNER,
        404: _NOT_FOUND,
        409: {"model": ErrorResponse, "description": "already_member"},
        422: {
            "model": ValidationErrorResponse | ErrorResponse,
            "description": (
                "Datos inválidos, cannot_invite_yourself o album_full (hasta 10 "
                "personas, RN-80)"
            ),
        },
        429: {"model": ErrorResponse, "description": "Más de 10 por minuto (D96)"},
    },
)
def invite_member(
    album_id: uuid.UUID, body: InviteRequest, user: CurrentUser, use_cases: UseCases
) -> InvitationResponse:
    """Invita por correo como editor o lector; solo el dueño (HU-10, RN-28).
    Si ese correo ya tenía una pendiente, la anula (RN-77)."""
    invitation = use_cases.invite_member().execute(
        user.id, user.email, album_id, str(body.email), body.album_role()
    )
    return present_invitation(invitation)


@invitations_router.get(
    "/{album_id}/invitations",
    responses={401: _UNAUTHORIZED, 403: _ONLY_OWNER, 404: _NOT_FOUND},
)
def list_invitations(
    album_id: uuid.UUID, user: CurrentUser, use_cases: UseCases
) -> InvitationListResponse:
    """Las invitaciones pendientes; solo el dueño (HU-11, RN-78)."""
    return present_invitations(use_cases.list_invitations().execute(user.id, album_id))


@invitations_router.delete(
    "/{album_id}/invitations/{invitation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={401: _UNAUTHORIZED, 403: _ONLY_OWNER, 404: _NOT_FOUND},
)
def revoke_invitation(
    album_id: uuid.UUID,
    invitation_id: uuid.UUID,
    user: CurrentUser,
    use_cases: UseCases,
) -> Response:
    """Anula una invitación; si ya no estaba pendiente, 204 igual (HU-11)."""
    use_cases.revoke_invitation().execute(user.id, album_id, invitation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
