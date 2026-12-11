"""Caso de uso: crear un álbum (HU-01, RF-06). Quien lo crea es su dueño (RN-03)."""

import uuid
from dataclasses import dataclass

from app.modules.albums.entities.album import Album, AlbumDates, AlbumRole, Category
from app.modules.albums.entities.errors import AlbumNameTakenError
from app.modules.albums.use_cases.ports import AlbumAccess, AlbumGateway
from app.shared.entities.clock import Clock
from app.shared.use_cases.ports import UnitOfWork


@dataclass(frozen=True)
class NewAlbum:
    name: str
    category: Category
    description: str | None
    dates: AlbumDates


class CreateAlbum:
    def __init__(
        self, albums: AlbumGateway, unit_of_work: UnitOfWork, clock: Clock
    ) -> None:
        self._albums = albums
        self._unit_of_work = unit_of_work
        self._clock = clock

    def execute(self, owner_id: uuid.UUID, data: NewAlbum) -> AlbumAccess:
        album = Album.create(
            owner_id=owner_id,
            name=data.name,
            category=data.category,
            description=data.description,
            dates=data.dates,
            now=self._clock(),
        )
        # Error claro antes de insertar; el índice único cubre dos a la vez.
        if self._albums.owner_has_name(owner_id, album.name):
            raise AlbumNameTakenError
        self._albums.add(album)
        self._unit_of_work.commit()
        return AlbumAccess(album, AlbumRole.OWNER)
