"""Puertos de miembros e invitaciones (A3 y A3b). Aparte de ports.py, que ya
llegaba a las 90 líneas."""

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.invitation import Invitation


@dataclass(frozen=True)
class Person:
    """Una cuenta vista desde albums: lo justo para nombrarla y escribirle.

    El correo solo sirve para los avisos; nunca sale en una respuesta (RN-78).
    """

    id: uuid.UUID
    first_name: str
    paternal_surname: str
    username: str
    email: str


class PeopleDirectory(Protocol):
    def get(self, user_id: uuid.UUID) -> Person | None:
        """La cuenta, o None si ya no existe."""
        ...


@dataclass(frozen=True)
class FoundInvitation:
    """Una invitación hallada por su token, con lo que hace falta del álbum.

    Es la única lectura del álbum sin filtrar por cuenta: quien tiene el
    token es la persona invitada (RN-76 lo comprueba después).
    """

    invitation: Invitation
    album_name: str
    album_owner_id: uuid.UUID


class InvitationGateway(Protocol):
    def add(self, invitation: Invitation, token_hash: str) -> None: ...

    def get(self, album_id: uuid.UUID, invitation_id: uuid.UUID) -> Invitation | None:
        """La invitación, solo si es de ese álbum."""
        ...

    def pending_of(self, album_id: uuid.UUID, now: datetime) -> list[Invitation]:
        """Sin usar, sin anular y sin vencer, de la más nueva a la más antigua."""
        ...

    def revoke_pending_to(self, album_id: uuid.UUID, email: str, now: datetime) -> None:
        """Anula las pendientes de ese correo en el álbum (RN-77)."""
        ...

    def revoke(self, invitation_id: uuid.UUID, now: datetime) -> None: ...

    def find_by_token_hash(
        self, token_hash: str, *, for_update: bool = False
    ) -> FoundInvitation | None:
        """Con for_update, bloquea la invitación hasta confirmar: dos
        aceptaciones a la vez no la usan dos veces."""
        ...

    def mark_used(self, invitation: Invitation) -> None:
        """Guarda used_at y used_by."""
        ...


@dataclass(frozen=True)
class AlbumMember:
    """Una persona del álbum como la ven los demás: sin correo (RN-78)."""

    user_id: uuid.UUID
    first_name: str
    paternal_surname: str
    username: str
    role: AlbumRole


class MemberGateway(Protocol):
    def list_of(self, album_id: uuid.UUID) -> list[AlbumMember]:
        """Los miembros, sin el dueño, por nombre, apellido y @usuario."""
        ...

    def get(self, album_id: uuid.UUID, user_id: uuid.UUID) -> AlbumMember | None:
        """El miembro, o None si esa cuenta no lo es (el dueño tampoco)."""
        ...

    def set_role(
        self, album_id: uuid.UUID, user_id: uuid.UUID, role: AlbumRole
    ) -> None:
        """Cambia el rol de un miembro (RN-69)."""
        ...

    def remove(self, album_id: uuid.UUID, user_id: uuid.UUID) -> None:
        """Lo saca del álbum; si ya no era miembro, no hace nada (RN-27, RN-70)."""
        ...

    def count(self, album_id: uuid.UUID) -> int:
        """Miembros del álbum, sin contar al dueño."""
        ...

    def has_email(self, album_id: uuid.UUID, email: str) -> bool:
        """Si una cuenta con ese correo (sin mayúsculas) ya es miembro."""
        ...

    def add(self, album_id: uuid.UUID, user_id: uuid.UUID, role: AlbumRole) -> None:
        """Lo agrega con ese rol; si ya era miembro, no cambia nada."""
        ...


class InvitationTokens(Protocol):
    def new(self) -> tuple[str, str]:
        """Un token para el enlace y su hash, que es lo único que se guarda."""
        ...

    def hash(self, token: str) -> str: ...
