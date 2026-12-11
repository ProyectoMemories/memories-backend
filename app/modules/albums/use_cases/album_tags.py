"""Casos de uso de las etiquetas de un álbum (A2, RF-29).

Poner (HU-06, con el tope de HU-09) y quitar (HU-08). Los dos bloquean la
fila del álbum, como editar y borrar en A1. Sin acceso: 404 (D60); miembro
sin permiso: 403 (D93).
"""

import uuid

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    AlbumNotFoundError,
    AlbumPermissionDeniedError,
)
from app.modules.albums.entities.tag import TagName, can_add_tags, check_room_for
from app.modules.albums.use_cases.ports import (
    AlbumAccess,
    AlbumGateway,
    TagGateway,
    VisibleTag,
)
from app.shared.use_cases.ports import UnitOfWork


def visible_tags(
    tags: TagGateway, access: AlbumAccess, user_id: uuid.UUID
) -> tuple[VisibleTag, ...]:
    """Las etiquetas del álbum y, en cada una, si esta cuenta puede quitarla."""
    return tuple(
        VisibleTag(tag.name.value, tag.can_remove(access.role, user_id))
        for tag in tags.tags_of(access.album.id)
    )


def _member_access(
    albums: AlbumGateway, album_id: uuid.UUID, user_id: uuid.UUID
) -> AlbumAccess:
    access = albums.find_for_user(album_id, user_id, for_update=True)
    if access is None:
        raise AlbumNotFoundError
    return access


class AddAlbumTag:
    def __init__(
        self, albums: AlbumGateway, tags: TagGateway, unit_of_work: UnitOfWork
    ) -> None:
        self._albums = albums
        self._tags = tags
        self._unit_of_work = unit_of_work

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, name: TagName
    ) -> tuple[VisibleTag, ...]:
        access = _member_access(self._albums, album_id, user_id)
        if not can_add_tags(access.role):
            raise AlbumPermissionDeniedError
        # La fila del álbum está bloqueada: dos pedidos cuentan de a uno (RN-75).
        check_room_for(self._tags.tags_of(access.album.id), name)
        self._tags.add(access.album.id, name, user_id)
        self._unit_of_work.commit()
        return visible_tags(self._tags, access, user_id)


class RemoveAlbumTag:
    def __init__(
        self, albums: AlbumGateway, tags: TagGateway, unit_of_work: UnitOfWork
    ) -> None:
        self._albums = albums
        self._tags = tags
        self._unit_of_work = unit_of_work

    def execute(self, user_id: uuid.UUID, album_id: uuid.UUID, name: TagName) -> None:
        access = _member_access(self._albums, album_id, user_id)
        if access.role is AlbumRole.VIEWER:
            raise AlbumPermissionDeniedError
        current = next(
            (tag for tag in self._tags.tags_of(access.album.id) if tag.name == name),
            None,
        )
        if current is None:
            return  # Ya no está: el resultado es el que se pedía (HU-08).
        if not current.can_remove(access.role, user_id):
            raise AlbumPermissionDeniedError
        # El editor filtra también por added_by: la escritura no depende solo
        # del chequeo de arriba.
        only_mine = None if access.role is AlbumRole.OWNER else user_id
        self._tags.remove(access.album.id, name, added_by=only_mine)
        self._unit_of_work.commit()
