"""Caso de uso: ponerle o cambiarle el texto a una foto (HU-37, RN-64, RN-91).

Una foto tiene como máximo un texto (uq_description_photo): escribir otro lo
reemplaza, con quien lo escribió ahora como autor.
"""

import uuid

from app.modules.albums.entities.description import (
    Description,
    can_write_photo_text,
)
from app.modules.albums.entities.errors import (
    AlbumPermissionDeniedError,
    DescriptionNotFoundError,
)
from app.modules.albums.use_cases.description_access import (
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
from app.shared.entities.clock import Clock
from app.shared.use_cases.ports import UnitOfWork


class SetPhotoDescription:
    def __init__(
        self,
        albums: AlbumGateway,
        photos: PhotoGateway,
        descriptions: DescriptionGateway,
        unit_of_work: UnitOfWork,
        clock: Clock,
    ) -> None:
        self._albums = albums
        self._photos = photos
        self._descriptions = descriptions
        self._unit_of_work = unit_of_work
        self._clock = clock

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, photo_id: uuid.UUID, text: str
    ) -> DescriptionView:
        # Con el álbum bloqueado, como DeletePhoto: la foto no se borra entre
        # que se revisa quién escribió el texto y se guarda el nuevo.
        access = writer_access(
            member_access(self._albums, album_id, user_id, for_update=True)
        )
        photo = find_photo(self._photos, access.album.id, photo_id)
        current = self._descriptions.of_photo(photo.album_id, photo.id)
        if not can_write_photo_text(photo, current, user_id, access.role):
            raise AlbumPermissionDeniedError
        written = Description.write(
            album_id=photo.album_id,
            written_by=user_id,
            text=text,
            now=self._clock(),
            photo_id=photo.id,
        )
        self._descriptions.put_on_photo(written)
        self._unit_of_work.commit()
        saved = self._descriptions.of_photo(photo.album_id, photo.id)
        if saved is None:  # no pasa con el álbum bloqueado
            raise DescriptionNotFoundError
        view = find_view(self._descriptions, saved.album_id, saved.id)
        return shown_to(view, user_id, access.role, photo)
