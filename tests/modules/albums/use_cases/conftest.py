"""Dobles de albums para probar los interactores sin base de datos."""

import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from app.modules.albums.entities.album import Album, AlbumRole
from app.modules.albums.entities.errors import AlbumNameTakenError
from app.modules.albums.use_cases.create_album import CreateAlbum
from app.modules.albums.use_cases.delete_album import DeleteAlbum
from app.modules.albums.use_cases.get_album import GetAlbum
from app.modules.albums.use_cases.list_my_albums import ListMyAlbums
from app.modules.albums.use_cases.ports import AlbumAccess
from app.modules.albums.use_cases.update_album import UpdateAlbum

NOW = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)


class FakeAlbumGateway:
    """Cumple AlbumGateway (lo comprueba mypy al pasarlo a los interactores)."""

    def __init__(self) -> None:
        self.albums: dict[uuid.UUID, Album] = {}
        self.members: dict[tuple[uuid.UUID, uuid.UUID], AlbumRole] = {}
        self.locked: list[uuid.UUID] = []

    def add(self, album: Album) -> None:
        if self.owner_has_name(album.owner_id, album.name):
            raise AlbumNameTakenError
        self.albums[album.id] = album

    def find_for_user(
        self, album_id: uuid.UUID, user_id: uuid.UUID, *, for_update: bool = False
    ) -> AlbumAccess | None:
        album = self.albums.get(album_id)
        if album is None:
            return None
        role = (
            AlbumRole.OWNER
            if album.owner_id == user_id
            else self.members.get((album_id, user_id))
        )
        if role is None:
            return None
        if for_update:
            self.locked.append(album_id)
        return AlbumAccess(album, role)

    def owner_has_name(
        self, owner_id: uuid.UUID, name: str, *, except_id: uuid.UUID | None = None
    ) -> bool:
        return any(
            a.owner_id == owner_id
            and a.name.lower() == name.lower()
            and a.id != except_id
            for a in self.albums.values()
        )

    def list_for_user(
        self, user_id: uuid.UUID, limit: int, before: uuid.UUID | None
    ) -> list[AlbumAccess]:
        found = [
            access
            for album_id in sorted(self.albums, reverse=True)
            if (before is None or album_id < before)
            and (access := self.find_for_user(album_id, user_id)) is not None
        ]
        return found[:limit]

    def save(self, album: Album) -> Album:
        assert self.albums[album.id].owner_id == album.owner_id
        saved = replace(album, updated_at=album.updated_at + timedelta(minutes=1))
        self.albums[album.id] = saved
        return saved

    def delete(self, album_id: uuid.UUID, owner_id: uuid.UUID) -> None:
        if self.albums[album_id].owner_id == owner_id:
            self.albums.pop(album_id)


class FakeUnitOfWork:
    def __init__(self) -> None:
        self.commits = 0

    def commit(self) -> None:
        self.commits += 1


class AlbumsKit:
    def __init__(self) -> None:
        self.albums = FakeAlbumGateway()
        self.unit_of_work = FakeUnitOfWork()
        self.clock = lambda: NOW

    def create_album(self) -> CreateAlbum:
        return CreateAlbum(self.albums, self.unit_of_work, self.clock)

    def list_my_albums(self) -> ListMyAlbums:
        return ListMyAlbums(self.albums)

    def get_album(self) -> GetAlbum:
        return GetAlbum(self.albums)

    def update_album(self) -> UpdateAlbum:
        return UpdateAlbum(self.albums, self.unit_of_work)

    def delete_album(self) -> DeleteAlbum:
        return DeleteAlbum(self.albums, self.unit_of_work)


@pytest.fixture
def kit() -> AlbumsKit:
    return AlbumsKit()
