"""Caso de uso: borrar un álbum con todo su contenido (HU-05, RF-06, RN-26).

Solo el dueño (RN-05). La app pide escribir el nombre para confirmar; la API
no pide la contraseña (spec albums, HU-05).
"""

import uuid

from app.modules.albums.use_cases.owner_access import owner_access
from app.modules.albums.use_cases.ports import AlbumGateway
from app.shared.use_cases.ports import UnitOfWork


class DeleteAlbum:
    def __init__(self, albums: AlbumGateway, unit_of_work: UnitOfWork) -> None:
        self._albums = albums
        self._unit_of_work = unit_of_work

    def execute(self, user_id: uuid.UUID, album_id: uuid.UUID) -> None:
        access = owner_access(self._albums, album_id, user_id)
        self._albums.delete(access.album.id, access.album.owner_id)
        self._unit_of_work.commit()
