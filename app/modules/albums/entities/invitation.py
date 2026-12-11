"""Invitaciones al álbum (RF-07, RF-21).

Reglas: RN-05 (solo invita el dueño), RN-28 (personal, de uso único, vence
en 24 h), RN-76 (es del correo), RN-77 (una pendiente por correo) y RN-80
(hasta 10 personas por álbum). D96.
"""

import uuid
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    AlbumFullError,
    CannotInviteYourselfError,
    InvitationExpiredError,
    InvitationForAnotherAccountError,
    InvitationNotFoundError,
)
from app.shared.entities.ids import new_id

INVITATION_LIFETIME = timedelta(hours=24)
# RN-80. Un solo número: más adelante dependerá del plan (fuera del MVP).
ALBUM_PEOPLE_LIMIT = 10


def normalize_email(email: str) -> str:
    """Los correos se comparan sin mayúsculas (uq_app_user_email_ci)."""
    return email.strip().lower()


@dataclass(frozen=True)
class Invitation:
    id: uuid.UUID
    album_id: uuid.UUID
    email: str
    role: AlbumRole
    invited_by: uuid.UUID | None
    created_at: datetime
    expires_at: datetime
    used_at: datetime | None = None
    used_by: uuid.UUID | None = None
    revoked_at: datetime | None = None

    @classmethod
    def create(
        cls,
        album_id: uuid.UUID,
        email: str,
        role: AlbumRole,
        invited_by: uuid.UUID,
        now: datetime,
    ) -> "Invitation":
        if role is AlbumRole.OWNER:
            # El esquema de la API ya lo impide; el dueño es uno solo (RN-03).
            raise ValueError("Solo se invita como editor o lector.")
        return cls(
            id=new_id(),
            album_id=album_id,
            email=normalize_email(email),
            role=role,
            invited_by=invited_by,
            created_at=now,
            expires_at=now + INVITATION_LIFETIME,
        )

    def is_pending(self, now: datetime) -> bool:
        """Sin usar, sin anular y sin vencer."""
        return (
            self.used_at is None and self.revoked_at is None and now < self.expires_at
        )

    def check_can_accept(self, email: str, now: datetime) -> None:
        """En este orden: un enlace usado o anulado no dice nada más."""
        if self.used_at is not None or self.revoked_at is not None:
            raise InvitationNotFoundError()
        if now >= self.expires_at:
            raise InvitationExpiredError()
        if normalize_email(email) != self.email:
            raise InvitationForAnotherAccountError()

    def accept(self, user_id: uuid.UUID, now: datetime) -> "Invitation":
        return replace(self, used_at=now, used_by=user_id)


def can_invite(role: AlbumRole) -> bool:
    """RN-05: solo el dueño invita."""
    return role is AlbumRole.OWNER


def check_not_yourself(own_email: str, invited_email: str) -> None:
    if normalize_email(own_email) == normalize_email(invited_email):
        raise CannotInviteYourselfError()


def check_room_for_person(people: int) -> None:
    """RN-80: people ya cuenta al dueño, los miembros y las pendientes."""
    if people >= ALBUM_PEOPLE_LIMIT:
        raise AlbumFullError()
