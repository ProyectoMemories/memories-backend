"""Descripciones del álbum (RF-10, A5): sueltas o de una foto (D33, D34).

Reglas: RN-36 (largo), RN-54 (quién escribe y borra), RN-55 (sin fecha ni
lugar), RN-90 (quién corrige) y RN-91 (quién escribe el texto de una foto).
"""

import uuid
from dataclasses import dataclass, replace
from datetime import datetime

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import InvalidDescriptionError
from app.modules.albums.entities.photo import Photo
from app.shared.entities.ids import new_id

MAX_DESCRIPTION_LENGTH = 2000  # RN-36, D39
DESCRIPTIONS_PAGE_SIZE = 30  # P3 de A5, como las fotos (D98)


def description_text(raw: str) -> str:
    """El texto sin los espacios de los bordes, de 1 a 2000 caracteres."""
    text = raw.strip()
    if not 1 <= len(text) <= MAX_DESCRIPTION_LENGTH:
        raise InvalidDescriptionError
    return text


def can_write_descriptions(role: AlbumRole) -> bool:
    """Escriben el dueño y los editores (RN-54)."""
    return role in (AlbumRole.OWNER, AlbumRole.EDITOR)


@dataclass(frozen=True)
class Description:
    id: uuid.UUID
    album_id: uuid.UUID
    photo_id: uuid.UUID | None  # None: texto suelto (D34)
    written_by: uuid.UUID | None  # None: la cuenta ya no existe (RN-15)
    text: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def write(
        cls,
        *,
        album_id: uuid.UUID,
        written_by: uuid.UUID,
        text: str,
        now: datetime,
        photo_id: uuid.UUID | None = None,
    ) -> "Description":
        return cls(
            id=new_id(),
            album_id=album_id,
            photo_id=photo_id,
            written_by=written_by,
            text=description_text(text),
            created_at=now,
            updated_at=now,
        )

    def corrected(self, text: str) -> "Description":
        return replace(self, text=description_text(text))

    def can_be_changed_by(self, user_id: uuid.UUID, role: AlbumRole) -> bool:
        """Solo su autor, si todavía escribe en el álbum (RN-90)."""
        return can_write_descriptions(role) and self.written_by == user_id

    def can_be_deleted_by(self, user_id: uuid.UUID, role: AlbumRole) -> bool:
        """El dueño borra todo; un editor, lo suyo (RN-54). Sin autor, solo el
        dueño (RN-15)."""
        if role is AlbumRole.OWNER:
            return True
        return role is AlbumRole.EDITOR and self.written_by == user_id


def can_write_photo_text(
    photo: Photo, current: Description | None, user_id: uuid.UUID, role: AlbumRole
) -> bool:
    """Quien subió la foto o el dueño (RN-91, como RN-83). Si el texto es de
    otra persona, solo el dueño lo reemplaza."""
    if not photo.can_be_changed_by(user_id, role):
        return False
    return current is None or role is AlbumRole.OWNER or current.written_by == user_id
