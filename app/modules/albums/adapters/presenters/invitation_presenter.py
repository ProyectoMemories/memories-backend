"""Salida de los interactores de invitaciones → respuesta HTTP."""

from app.modules.albums.adapters.presenters.invitation_responses import (
    InvitationListResponse,
    InvitationPreviewResponse,
    InvitationResponse,
    InviterResponse,
    JoinedAlbumResponse,
)
from app.modules.albums.entities.invitation import Invitation
from app.modules.albums.use_cases.accept_invitation import (
    InvitationPreview,
    JoinedAlbum,
)


def present_invitation(invitation: Invitation) -> InvitationResponse:
    return InvitationResponse(
        id=invitation.id,
        email=invitation.email,
        role=invitation.role,
        created_at=invitation.created_at,
        expires_at=invitation.expires_at,
    )


def present_invitations(invitations: list[Invitation]) -> InvitationListResponse:
    return InvitationListResponse(items=[present_invitation(i) for i in invitations])


def present_preview(preview: InvitationPreview) -> InvitationPreviewResponse:
    inviter = preview.invited_by
    return InvitationPreviewResponse(
        album_id=preview.album_id,
        album_name=preview.album_name,
        role=preview.role,
        invited_by=(
            InviterResponse(
                first_name=inviter.first_name,
                paternal_surname=inviter.paternal_surname,
                username=inviter.username,
            )
            if inviter is not None
            else None
        ),
        expires_at=preview.expires_at,
    )


def present_joined(joined: JoinedAlbum) -> JoinedAlbumResponse:
    return JoinedAlbumResponse(album_id=joined.album_id, role=joined.role)
