"""Caso de uso: guardar el orden de las fotos (A4e, HU-31, RF-34, RN-88, D104)."""

import uuid
from collections.abc import Sequence

from app.modules.albums.entities.errors import AlbumPermissionDeniedError
from app.modules.albums.entities.photo_arrangement import (
    can_arrange_photos,
    check_arrangement,
)
from app.modules.albums.use_cases.owner_access import member_access
from app.modules.albums.use_cases.photo_ports import PhotoGateway
from app.modules.albums.use_cases.ports import AlbumGateway
from app.shared.use_cases.ports import UnitOfWork


class ArrangePhotos:
    """Recibe la lista entera, en el orden nuevo (P4). Con el álbum bloqueado
    nadie sube ni borra fotos entre que se revisa la lista y se guarda."""

    def __init__(
        self, albums: AlbumGateway, photos: PhotoGateway, unit_of_work: UnitOfWork
    ) -> None:
        self._albums = albums
        self._photos = photos
        self._unit_of_work = unit_of_work

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, photo_ids: Sequence[uuid.UUID]
    ) -> None:
        access = member_access(self._albums, album_id, user_id, for_update=True)
        album = access.album
        if not can_arrange_photos(access.role):
            raise AlbumPermissionDeniedError
        check_arrangement(self._photos.ids_of_album(album.id), photo_ids)
        self._photos.arrange(album.id, photo_ids)
        # Quien pasa las páginas con un cursor de antes recibe 409 (P3).
        self._albums.save(album.photos_arranged())
        self._unit_of_work.commit()
