"""Casos de uso: ver y anular las invitaciones pendientes (HU-11, RN-78).

Solo el dueño las ve, con su correo. Sin acceso: 404 (D60); miembro: 403
(D93).
"""

import uuid

from app.modules.albums.entities.errors import InvitationNotFoundError
from app.modules.albums.entities.invitation import Invitation
from app.modules.albums.use_cases.member_ports import InvitationGateway
from app.modules.albums.use_cases.owner_access import owner_access
from app.modules.albums.use_cases.ports import AlbumGateway
from app.shared.entities.clock import Clock
from app.shared.use_cases.ports import UnitOfWork


class ListInvitations:
    def __init__(
        self, albums: AlbumGateway, invitations: InvitationGateway, clock: Clock
    ) -> None:
        self._albums = albums
        self._invitations = invitations
        self._clock = clock

    def execute(self, user_id: uuid.UUID, album_id: uuid.UUID) -> list[Invitation]:
        owner_access(self._albums, album_id, user_id, for_update=False)
        return self._invitations.pending_of(album_id, self._clock())


class RevokeInvitation:
    def __init__(
        self,
        albums: AlbumGateway,
        invitations: InvitationGateway,
        unit_of_work: UnitOfWork,
        clock: Clock,
    ) -> None:
        self._albums = albums
        self._invitations = invitations
        self._unit_of_work = unit_of_work
        self._clock = clock

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, invitation_id: uuid.UUID
    ) -> None:
        owner_access(self._albums, album_id, user_id)
        invitation = self._invitations.get(album_id, invitation_id)
        if invitation is None:
            raise InvitationNotFoundError
        now = self._clock()
        if not invitation.is_pending(now):
            return  # Ya no servía: el resultado es el que se pedía (HU-11).
        self._invitations.revoke(invitation.id, now)
        self._unit_of_work.commit()
