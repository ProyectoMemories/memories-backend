"""Casos de uso: ver y aceptar una invitación (HU-12; RN-28, RN-76, D96).

Con sesión: solo la cuenta del correo invitado. Errores en este orden: no
existe, usada o anulada (404); vencida (400); de otro correo (403).
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import InvitationNotFoundError
from app.modules.albums.use_cases.invitation_mailer import InvitationMailer
from app.modules.albums.use_cases.member_ports import (
    FoundInvitation,
    InvitationGateway,
    InvitationTokens,
    MemberGateway,
    PeopleDirectory,
    Person,
)
from app.modules.albums.use_cases.ports import AlbumGateway
from app.shared.entities.clock import Clock
from app.shared.use_cases.ports import UnitOfWork


@dataclass(frozen=True)
class InvitationPreview:
    """Lo que ve la persona antes de decidir (D96, P3)."""

    album_id: uuid.UUID
    album_name: str
    role: AlbumRole
    invited_by: Person | None  # None si esa cuenta ya no existe
    expires_at: datetime


@dataclass(frozen=True)
class JoinedAlbum:
    album_id: uuid.UUID
    role: AlbumRole


def _valid(
    invitations: InvitationGateway,
    tokens: InvitationTokens,
    token: str,
    email: str,
    now: datetime,
    *,
    for_update: bool = False,
) -> FoundInvitation:
    found = invitations.find_by_token_hash(tokens.hash(token), for_update=for_update)
    if found is None:
        raise InvitationNotFoundError
    found.invitation.check_can_accept(email, now)
    return found


class PreviewInvitation:
    def __init__(
        self,
        invitations: InvitationGateway,
        tokens: InvitationTokens,
        people: PeopleDirectory,
        clock: Clock,
    ) -> None:
        self._invitations = invitations
        self._tokens = tokens
        self._people = people
        self._clock = clock

    def execute(self, user_email: str, token: str) -> InvitationPreview:
        found = _valid(
            self._invitations, self._tokens, token, user_email, self._clock()
        )
        invitation = found.invitation
        inviter = (
            self._people.get(invitation.invited_by)
            if invitation.invited_by is not None
            else None
        )
        return InvitationPreview(
            invitation.album_id,
            found.album_name,
            invitation.role,
            inviter,
            invitation.expires_at,
        )


class AcceptInvitation:
    def __init__(
        self,
        albums: AlbumGateway,
        members: MemberGateway,
        invitations: InvitationGateway,
        people: PeopleDirectory,
        tokens: InvitationTokens,
        mailer: InvitationMailer,
        unit_of_work: UnitOfWork,
        clock: Clock,
    ) -> None:
        self._albums = albums
        self._members = members
        self._invitations = invitations
        self._people = people
        self._tokens = tokens
        self._mailer = mailer
        self._unit_of_work = unit_of_work
        self._clock = clock

    def execute(self, user_id: uuid.UUID, user_email: str, token: str) -> JoinedAlbum:
        now = self._clock()
        # Bloqueada hasta confirmar: dos aceptaciones a la vez no la usan dos veces.
        found = _valid(
            self._invitations, self._tokens, token, user_email, now, for_update=True
        )
        invitation = found.invitation
        current = self._albums.find_for_user(invitation.album_id, user_id)
        if current is None:
            self._members.add(invitation.album_id, user_id, invitation.role)
        self._invitations.mark_used(invitation.accept(user_id, now))
        self._unit_of_work.commit()
        if current is not None:
            # Ya era miembro (o es el dueño): su rol no cambia (HU-12).
            return JoinedAlbum(invitation.album_id, current.role)
        self._tell_owner(found, user_id)
        return JoinedAlbum(invitation.album_id, invitation.role)

    def _tell_owner(self, found: FoundInvitation, user_id: uuid.UUID) -> None:
        """D96 (P8): aviso al dueño. Si alguna cuenta ya no está, no se manda."""
        owner = self._people.get(found.album_owner_id)
        member = self._people.get(user_id)
        if owner is not None and member is not None:
            self._mailer.accepted(owner, member, found.album_name)
