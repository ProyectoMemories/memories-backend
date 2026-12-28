"""Puertos de albums: lo que los interactores necesitan del exterior."""

import uuid
from dataclasses import dataclass
from typing import Protocol

from app.modules.albums.entities.album import Album, AlbumCover, AlbumRole
from app.modules.albums.entities.tag import AlbumTag, TagName


@dataclass(frozen=True)
class AlbumAccess:
    """Un álbum visto por una cuenta: con el rol que esa cuenta tiene en él."""

    album: Album
    role: AlbumRole


@dataclass(frozen=True)
class AlbumOwner:
    """Quién es el dueño, para "COMPARTIDOS CONMIGO" (HU-13). Sin correo."""

    first_name: str
    paternal_surname: str
    username: str


@dataclass(frozen=True)
class AlbumListItem(AlbumAccess):
    """Un álbum de la lista de Inicio: con su dueño (A3b)."""

    owner: AlbumOwner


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
    ) -> list[AlbumListItem]:
        """Álbumes donde es dueño o miembro, del más nuevo al más antiguo, con
        el nombre de su dueño."""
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

    def set_cover(self, album_id: uuid.UUID, cover: AlbumCover | None) -> None:
        """Cambia o quita la portada (RN-23). Una foto de portada debe ser
        del mismo álbum (fk_album_cover_photo)."""
        ...


@dataclass(frozen=True)
class VisibleTag:
    """Una etiqueta tal como la ve una cuenta: si ella puede quitarla (RN-72)."""

    name: str
    removable: bool


@dataclass(frozen=True)
class AlbumDetail:
    """Un álbum abierto: lo de AlbumAccess más sus etiquetas (A2) y cuántos
    textos sueltos (A5) y recuerdos (M1) tiene."""

    album: Album
    role: AlbumRole
    tags: tuple[VisibleTag, ...]
    standalone_description_count: int  # P4 de A5: "3 TEXTOS SUELTOS"
    memory_count: int  # P6 de M1: los recuerdos que no fallaron


class MemoryCounter(Protocol):
    """Cuántos recuerdos tiene el álbum. Lo implementa memories y lo conecta
    main.py: albums no conoce memories (design de M1 §4)."""

    def count_in_album(self, album_id: uuid.UUID) -> int: ...


class TagGateway(Protocol):
    def tags_of(self, album_id: uuid.UUID) -> list[AlbumTag]:
        """Las etiquetas del álbum, en orden alfabético."""
        ...

    def add(self, album_id: uuid.UUID, name: TagName, added_by: uuid.UUID) -> None:
        """Pone la etiqueta (y la crea si nadie la usaba). Si el álbum ya la
        tiene, no hace nada ni cambia quién la puso."""
        ...

    def remove(
        self, album_id: uuid.UUID, name: TagName, *, added_by: uuid.UUID | None = None
    ) -> None:
        """Quita la etiqueta del álbum; con added_by, solo si la puso esa
        cuenta. La base borra la etiqueta si ya nadie la usa (RN-74, D94)."""
        ...
