"""Caso de uso: borrar un álbum con todo su contenido (HU-05, RF-06, RN-26).

Solo el dueño (RN-05). La app pide escribir el nombre para confirmar; la API
no pide la contraseña (spec albums, HU-05). Los archivos de sus fotos y su
portada se borran de S3 después de confirmar (D97, HU-21).
"""

import uuid

from app.modules.albums.use_cases.owner_access import owner_access
from app.modules.albums.use_cases.photo_access import delete_files_quietly
from app.modules.albums.use_cases.photo_ports import PhotoGateway, PhotoStorage
from app.modules.albums.use_cases.ports import AlbumGateway
from app.shared.use_cases.ports import UnitOfWork


class DeleteAlbum:
    def __init__(
        self,
        albums: AlbumGateway,
        photos: PhotoGateway,
        storage: PhotoStorage,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._albums = albums
        self._photos = photos
        self._storage = storage
        self._unit_of_work = unit_of_work

    def execute(self, user_id: uuid.UUID, album_id: uuid.UUID) -> None:
        access = owner_access(self._albums, album_id, user_id)
        album = access.album
        # Las claves se leen antes: la cascada borra las filas de las fotos.
        keys = self._photos.keys_of_album(album.id)
        if album.cover is not None and album.cover.upload_key is not None:
            keys.append(album.cover.upload_key)
        self._albums.delete(album.id, album.owner_id)
        self._unit_of_work.commit()
        if keys:
            delete_files_quietly(self._storage, keys)
