"""Composición de albums: conecta cada puerto con su adaptador, por petición."""

from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.album_gateway import SqlAlbumGateway
from app.modules.albums.adapters.gateways.tag_gateway import SqlTagGateway
from app.modules.albums.use_cases.album_tags import AddAlbumTag, RemoveAlbumTag
from app.modules.albums.use_cases.create_album import CreateAlbum
from app.modules.albums.use_cases.delete_album import DeleteAlbum
from app.modules.albums.use_cases.get_album import GetAlbum
from app.modules.albums.use_cases.list_my_albums import ListMyAlbums
from app.modules.albums.use_cases.update_album import UpdateAlbum
from app.shared.adapters.sql_unit_of_work import SqlUnitOfWork
from app.shared.entities.clock import Clock, utc_now


class AlbumsUseCaseFactory:
    """Interactores de una petición; implementa AlbumsUseCases (controllers)."""

    def __init__(self, session: Session, clock: Clock) -> None:
        self._albums = SqlAlbumGateway(session)
        self._tags = SqlTagGateway(session)
        self._unit_of_work = SqlUnitOfWork(session)
        self._clock = clock

    def create_album(self) -> CreateAlbum:
        return CreateAlbum(self._albums, self._unit_of_work, self._clock)

    def list_my_albums(self) -> ListMyAlbums:
        return ListMyAlbums(self._albums)

    def get_album(self) -> GetAlbum:
        return GetAlbum(self._albums, self._tags)

    def update_album(self) -> UpdateAlbum:
        return UpdateAlbum(self._albums, self._tags, self._unit_of_work)

    def delete_album(self) -> DeleteAlbum:
        return DeleteAlbum(self._albums, self._unit_of_work)

    def add_album_tag(self) -> AddAlbumTag:
        return AddAlbumTag(self._albums, self._tags, self._unit_of_work)

    def remove_album_tag(self) -> RemoveAlbumTag:
        return RemoveAlbumTag(self._albums, self._tags, self._unit_of_work)


class AlbumsModule:
    def __init__(self, clock: Clock = utc_now) -> None:
        self._clock = clock

    def use_cases(self, session: Session) -> AlbumsUseCaseFactory:
        return AlbumsUseCaseFactory(session, self._clock)
