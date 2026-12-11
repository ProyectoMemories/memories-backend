"""Etiquetas del álbum (RF-29): funcionan como hashtags.

Reglas: RN-41 (formato), RN-53 (solo en álbumes, sin máximo), RN-72 (quién las
quita) y RN-73 (en minúsculas). RN-74 (borrar las que nadie usa) la cumple la
base con un trigger (D94).
"""

import unicodedata
import uuid
from dataclasses import dataclass

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import InvalidTagError

TAG_MAX = 50


def _allowed(char: str) -> bool:
    # isalpha e isdecimal, no isalnum: isalnum acepta '²' o '½', que el CHECK
    # de la base ([[:alnum:]_]) podría no aceptar.
    return char.isalpha() or char.isdecimal() or char == "_"


@dataclass(frozen=True)
class TagName:
    """El nombre ya normalizado: sin '#', en NFC y en minúsculas."""

    value: str

    @classmethod
    def parse(cls, text: str) -> "TagName":
        cleaned = text.strip().removeprefix("#")
        # NFC: una "é" escrita como "e" + tilde combinada cuenta como "é".
        cleaned = unicodedata.normalize("NFC", cleaned.lower())
        if not 1 <= len(cleaned) <= TAG_MAX or not all(map(_allowed, cleaned)):
            raise InvalidTagError()
        return cls(cleaned)


@dataclass(frozen=True)
class AlbumTag:
    """Una etiqueta puesta en un álbum y quién la puso (None si ya no existe)."""

    name: TagName
    added_by: uuid.UUID | None

    def can_remove(self, role: AlbumRole, user_id: uuid.UUID) -> bool:
        """RN-72: el dueño, todas; el editor, solo las suyas; el lector, ninguna."""
        if role is AlbumRole.OWNER:
            return True
        return role is AlbumRole.EDITOR and self.added_by == user_id


def can_add_tags(role: AlbumRole) -> bool:
    """RN-05: ponen etiquetas el dueño y los editores."""
    return role in (AlbumRole.OWNER, AlbumRole.EDITOR)
