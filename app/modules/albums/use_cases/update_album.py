"""Caso de uso: editar un álbum (HU-04, RF-06) y elegir el orden de sus fotos
(HU-30, RN-87). Solo el dueño (RN-05)."""

import uuid
from dataclasses import dataclass
from datetime import date
from enum import Enum

from app.modules.albums.entities.album import AlbumDates, Category, PhotoOrder
from app.modules.albums.entities.errors import AlbumNameTakenError
from app.modules.albums.use_cases.album_tags import visible_tags
from app.modules.albums.use_cases.owner_access import owner_access
from app.modules.albums.use_cases.ports import (
    AlbumAccess,
    AlbumDetail,
    AlbumGateway,
    TagGateway,
)
from app.shared.use_cases.ports import UnitOfWork


class Unchanged(Enum):
    UNCHANGED = "unchanged"


# "No lo envió": distinto de None, que en la descripción y las fechas las borra.
UNCHANGED = Unchanged.UNCHANGED


@dataclass(frozen=True)
class AlbumChanges:
    name: str | Unchanged = UNCHANGED
    category: Category | Unchanged = UNCHANGED
    description: str | None | Unchanged = UNCHANGED
    date_start: date | None | Unchanged = UNCHANGED
    date_end: date | None | Unchanged = UNCHANGED
    photo_order: PhotoOrder | Unchanged = UNCHANGED


class UpdateAlbum:
    def __init__(
        self, albums: AlbumGateway, tags: TagGateway, unit_of_work: UnitOfWork
    ) -> None:
        self._albums = albums
        self._tags = tags
        self._unit_of_work = unit_of_work

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, changes: AlbumChanges
    ) -> AlbumDetail:
        access = self._update(user_id, album_id, changes)
        tags = visible_tags(self._tags, access, user_id)
        return AlbumDetail(access.album, access.role, tags)

    def _update(
        self, user_id: uuid.UUID, album_id: uuid.UUID, changes: AlbumChanges
    ) -> AlbumAccess:
        access = owner_access(self._albums, album_id, user_id)
        album = access.album
        edited = album.edit(
            name=_pick(changes.name, album.name),
            category=_pick(changes.category, album.category),
            description=_pick(changes.description, album.description),
            # La fecha se revisa completa: inicio y fin juntos (RN-25).
            dates=AlbumDates.of(
                _pick(changes.date_start, album.dates.start),
                _pick(changes.date_end, album.dates.end),
            ),
        ).change_photo_order(_pick(changes.photo_order, album.photo_order))
        if edited == album:
            return access
        if edited.name.lower() != album.name.lower() and self._albums.owner_has_name(
            album.owner_id, edited.name, except_id=album.id
        ):
            raise AlbumNameTakenError
        saved = self._albums.save(edited)
        self._unit_of_work.commit()
        return AlbumAccess(saved, access.role)


def _pick[T](new: T | Unchanged, current: T) -> T:
    return current if isinstance(new, Unchanged) else new
