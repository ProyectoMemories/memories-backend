"""Caso de uso: corregir un texto (HU-38, RN-90). Solo su autor.

`updated_at` lo pone el trigger de la base. Los recuerdos ya generados no
cambian (RN-58).
"""

import uuid

from app.modules.albums.entities.errors import AlbumPermissionDeniedError
from app.modules.albums.entities.photo import Photo
from app.modules.albums.use_cases.description_access import (
    find_description,
    find_view,
    shown_to,
    writer_access,
)
from app.modules.albums.use_cases.description_ports import (
    DescriptionGateway,
    DescriptionView,
)
from app.modules.albums.use_cases.owner_access import member_access
from app.modules.albums.use_cases.photo_access import find_photo
from app.modules.albums.use_cases.photo_ports import PhotoGateway
from app.modules.albums.use_cases.ports import AlbumGateway
from app.shared.use_cases.ports import UnitOfWork


class ChangeDescription:
    def __init__(
        self,
        albums: AlbumGateway,
        photos: PhotoGateway,
        descriptions: DescriptionGateway,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._albums = albums
        self._photos = photos
        self._descriptions = descriptions
        self._unit_of_work = unit_of_work

    def execute(
        self,
        user_id: uuid.UUID,
        album_id: uuid.UUID,
        description_id: uuid.UUID,
        text: str,
    ) -> DescriptionView:
        # Con el álbum bloqueado, como el PUT de la foto: si alguien reemplaza
        # el texto a la vez, se revisa el autor que quedó (RN-90, RN-91).
        access = writer_access(
            member_access(self._albums, album_id, user_id, for_update=True)
        )
        description = find_description(
            self._descriptions, access.album.id, description_id
        )
        if not description.can_be_changed_by(user_id, access.role):
            raise AlbumPermissionDeniedError
        corrected = description.corrected(text)
        if corrected != description:
            self._descriptions.change_text(corrected)
            self._unit_of_work.commit()
        view = find_view(self._descriptions, description.album_id, description.id)
        return shown_to(view, user_id, access.role, self._photo_of(view))

    def _photo_of(self, view: DescriptionView) -> Photo | None:
        photo_id = view.description.photo_id
        if photo_id is None:
            return None
        return find_photo(self._photos, view.description.album_id, photo_id)
