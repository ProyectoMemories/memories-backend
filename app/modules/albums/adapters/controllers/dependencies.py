"""Inyección de dependencias de los controllers de albums.

Igual que en users: `main.open_request_scope` deja en `request.state.albums`
la fábrica de interactores de la petición (CLAUDE.md §7).

`CurrentUser` se toma de auth solo aquí: es lo único que albums usa de otro
módulo (contrato de import-linter en pyproject.toml).
"""

from typing import Annotated, Protocol

from fastapi import Depends, Request

from app.modules.albums.use_cases.accept_invitation import (
    AcceptInvitation,
    PreviewInvitation,
)
from app.modules.albums.use_cases.album_cover import (
    GetCover,
    RemoveCover,
    SetCoverPhoto,
    UploadCover,
)
from app.modules.albums.use_cases.album_invitations import (
    ListInvitations,
    RevokeInvitation,
)
from app.modules.albums.use_cases.album_members import (
    ChangeMemberRole,
    LeaveAlbum,
    ListMembers,
    RemoveMember,
)
from app.modules.albums.use_cases.album_photos import (
    DeletePhoto,
    GetPhotoFile,
    ListPhotos,
    UpdatePhoto,
    UploadPhoto,
)
from app.modules.albums.use_cases.album_tags import AddAlbumTag, RemoveAlbumTag
from app.modules.albums.use_cases.arrange_photos import ArrangePhotos
from app.modules.albums.use_cases.arrange_texts import ArrangeTexts
from app.modules.albums.use_cases.change_description import ChangeDescription
from app.modules.albums.use_cases.create_album import CreateAlbum
from app.modules.albums.use_cases.delete_album import DeleteAlbum
from app.modules.albums.use_cases.delete_description import DeleteDescription
from app.modules.albums.use_cases.get_album import GetAlbum
from app.modules.albums.use_cases.invite_member import InviteMember
from app.modules.albums.use_cases.list_descriptions import ListDescriptions
from app.modules.albums.use_cases.list_my_albums import ListMyAlbums
from app.modules.albums.use_cases.search_places import ReversePlace, SearchPlaces
from app.modules.albums.use_cases.set_photo_description import SetPhotoDescription
from app.modules.albums.use_cases.update_album import UpdateAlbum
from app.modules.albums.use_cases.write_description import WriteDescription
from app.modules.auth.adapters.controllers.dependencies import CurrentUser

__all__ = ["CurrentUser", "UseCases"]


class AlbumsUseCases(Protocol):
    """Lo que los controllers necesitan; lo implementa frameworks/composition.py."""

    def create_album(self) -> CreateAlbum: ...

    def list_my_albums(self) -> ListMyAlbums: ...

    def get_album(self) -> GetAlbum: ...

    def update_album(self) -> UpdateAlbum: ...

    def delete_album(self) -> DeleteAlbum: ...

    def add_album_tag(self) -> AddAlbumTag: ...

    def remove_album_tag(self) -> RemoveAlbumTag: ...

    def invite_member(self) -> InviteMember: ...

    def list_invitations(self) -> ListInvitations: ...

    def revoke_invitation(self) -> RevokeInvitation: ...

    def preview_invitation(self) -> PreviewInvitation: ...

    def accept_invitation(self) -> AcceptInvitation: ...

    def list_members(self) -> ListMembers: ...

    def change_member_role(self) -> ChangeMemberRole: ...

    def remove_member(self) -> RemoveMember: ...

    def leave_album(self) -> LeaveAlbum: ...

    def upload_photo(self) -> UploadPhoto: ...

    def list_photos(self) -> ListPhotos: ...

    def get_photo_file(self) -> GetPhotoFile: ...

    def delete_photo(self) -> DeletePhoto: ...

    def update_photo(self) -> UpdatePhoto: ...

    def arrange_photos(self) -> ArrangePhotos: ...

    def write_description(self) -> WriteDescription: ...

    def list_descriptions(self) -> ListDescriptions: ...

    def arrange_texts(self) -> ArrangeTexts: ...

    def set_photo_description(self) -> SetPhotoDescription: ...

    def change_description(self) -> ChangeDescription: ...

    def delete_description(self) -> DeleteDescription: ...

    def search_places(self) -> SearchPlaces: ...

    def reverse_place(self) -> ReversePlace: ...

    def set_cover_photo(self) -> SetCoverPhoto: ...

    def upload_cover(self) -> UploadCover: ...

    def remove_cover(self) -> RemoveCover: ...

    def get_cover(self) -> GetCover: ...


def get_albums_use_cases(request: Request) -> AlbumsUseCases:
    use_cases: AlbumsUseCases = request.state.albums  # lo deja main.open_request_scope
    return use_cases


UseCases = Annotated[AlbumsUseCases, Depends(get_albums_use_cases)]
