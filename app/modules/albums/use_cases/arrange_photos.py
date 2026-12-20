"""Caso de uso: guardar el orden a mano de las fotos (A4e, HU-31, RF-34, RN-88)."""

import uuid
from collections.abc import Sequence

from app.modules.albums.entities.album import AlbumRole, PhotoOrder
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
        if not can_arrange_photos(access.role, album.photo_order):
            raise AlbumPermissionDeniedError
        check_arrangement(self._photos.ids_of_album(album.id), photo_ids)
        self._photos.arrange(album.id, photo_ids)
        if access.role is AlbumRole.OWNER and album.photo_order != PhotoOrder.CUSTOM:
            self._albums.save(album.change_photo_order(PhotoOrder.CUSTOM))
        self._unit_of_work.commit()
