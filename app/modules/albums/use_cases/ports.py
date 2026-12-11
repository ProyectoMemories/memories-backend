"""Puertos de albums: lo que los interactores necesitan del exterior."""

import uuid
from dataclasses import dataclass
from typing import Protocol

from app.modules.albums.entities.album import Album, AlbumRole


@dataclass(frozen=True)
class AlbumAccess:
    """Un álbum visto por una cuenta: con el rol que esa cuenta tiene en él."""

    album: Album
    role: AlbumRole


class AlbumGateway(Protocol):
    def add(self, album: Album) -> None:
        """Guarda un álbum nuevo. Lanza AlbumNameTakenError si el dueño ya
        tiene uno con ese nombre (RN-21, índice uq_album_owner_name_ci)."""
        ...

    def find_for_user(
        self, album_id: uuid.UUID, user_id: uuid.UUID, *, for_update: bool = False
    ) -> AlbumAccess | None:
        """El álbum con el rol de esa cuenta, o None si no existe o no tiene
        acceso (D60). Con for_update, bloquea la fila hasta confirmar."""
        ...

    def owner_has_name(
        self, owner_id: uuid.UUID, name: str, *, except_id: uuid.UUID | None = None
    ) -> bool:
        """Si el dueño ya tiene otro álbum con ese nombre, sin mayúsculas."""
        ...

    def list_for_user(
        self, user_id: uuid.UUID, limit: int, before: uuid.UUID | None
    ) -> list[AlbumAccess]:
        """Álbumes donde es dueño o miembro, del más nuevo al más antiguo."""
        ...

    def save(self, album: Album) -> Album:
        """Guarda los cambios, solo si album.owner_id sigue siendo el dueño, y
        devuelve el álbum con su updated_at nuevo. Lanza AlbumNameTakenError
        como add."""
        ...

    def delete(self, album_id: uuid.UUID, owner_id: uuid.UUID) -> None:
        """Borra el álbum si es de ese dueño; la base borra en cascada su
        contenido (RN-26)."""
        ...
