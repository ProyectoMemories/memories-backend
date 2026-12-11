"""Caso de uso: invitar a alguien al álbum (HU-10; RN-28, RN-77, RN-80, D96).

Solo el dueño (RN-05). La respuesta es la misma tenga cuenta o no el correo:
nadie averigua qué correos están registrados.
"""

import uuid
from datetime import datetime

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import AlreadyMemberError
from app.modules.albums.entities.invitation import (
    Invitation,
    check_not_yourself,
    check_room_for_person,
    normalize_email,
)
from app.modules.albums.use_cases.invitation_mailer import InvitationMailer
from app.modules.albums.use_cases.member_ports import (
    InvitationGateway,
    InvitationTokens,
    MemberGateway,
    PeopleDirectory,
)
from app.modules.albums.use_cases.owner_access import owner_access
from app.modules.albums.use_cases.ports import AlbumGateway
from app.shared.entities.clock import Clock
from app.shared.use_cases.ports import UnitOfWork


class InviteMember:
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

    def execute(
        self,
        user_id: uuid.UUID,
        user_email: str,
        album_id: uuid.UUID,
        email: str,
        role: AlbumRole,
    ) -> Invitation:
        # El álbum queda bloqueado: dos invitaciones a la vez cuentan de a una.
        access = owner_access(self._albums, album_id, user_id)
        email = normalize_email(email)
        check_not_yourself(user_email, email)
        if self._members.has_email(album_id, email):
            raise AlreadyMemberError
        now = self._clock()
        self._check_room(album_id, email, now)
        self._invitations.revoke_pending_to(album_id, email, now)
        token, token_hash = self._tokens.new()
        invitation = Invitation.create(album_id, email, role, user_id, now)
        self._invitations.add(invitation, token_hash)
        self._unit_of_work.commit()
        inviter = self._people.get(user_id)
        if inviter is not None:
            self._mailer.invite(email, access.album.name, inviter, role, token)
        return invitation

    def _check_room(self, album_id: uuid.UUID, email: str, now: datetime) -> None:
        """RN-80: dueño + miembros + pendientes de otros correos (la de este
        correo se reemplaza, RN-77)."""
        pending = self._invitations.pending_of(album_id, now)
        others = sum(1 for invitation in pending if invitation.email != email)
        check_room_for_person(1 + self._members.count(album_id) + others)
