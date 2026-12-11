"""Inyección de dependencias de los controllers de albums.

Igual que en users: `main.open_request_scope` deja en `request.state.albums`
la fábrica de interactores de la petición (CLAUDE.md §7).
"""

from typing import Annotated, Protocol

from fastapi import Depends, Request

from app.modules.albums.use_cases.album_tags import AddAlbumTag, RemoveAlbumTag
from app.modules.albums.use_cases.create_album import CreateAlbum
from app.modules.albums.use_cases.delete_album import DeleteAlbum
from app.modules.albums.use_cases.get_album import GetAlbum
from app.modules.albums.use_cases.list_my_albums import ListMyAlbums
from app.modules.albums.use_cases.update_album import UpdateAlbum


class AlbumsUseCases(Protocol):
    """Lo que los controllers necesitan; lo implementa frameworks/composition.py."""

    def create_album(self) -> CreateAlbum: ...

    def list_my_albums(self) -> ListMyAlbums: ...

    def get_album(self) -> GetAlbum: ...

    def update_album(self) -> UpdateAlbum: ...

    def delete_album(self) -> DeleteAlbum: ...

    def add_album_tag(self) -> AddAlbumTag: ...

    def remove_album_tag(self) -> RemoveAlbumTag: ...


def get_albums_use_cases(request: Request) -> AlbumsUseCases:
    use_cases: AlbumsUseCases = request.state.albums  # lo deja main.open_request_scope
    return use_cases


UseCases = Annotated[AlbumsUseCases, Depends(get_albums_use_cases)]
