"""Caso de uso: borrar un texto, suelto o de una foto (HU-39, RN-54, RN-58).

Lo borran su autor o el dueño; sin autor, solo el dueño (RN-15). Los recuerdos
ya generados no cambian: memory_item deja el texto en NULL (RN-58).
"""

import uuid

from app.modules.albums.entities.errors import AlbumPermissionDeniedError
from app.modules.albums.use_cases.description_access import (
    find_description,
    writer_access,
)
from app.modules.albums.use_cases.description_ports import DescriptionGateway
from app.modules.albums.use_cases.owner_access import member_access
from app.modules.albums.use_cases.ports import AlbumGateway
from app.shared.use_cases.ports import UnitOfWork


class DeleteDescription:
    def __init__(
        self,
        albums: AlbumGateway,
        descriptions: DescriptionGateway,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._albums = albums
        self._descriptions = descriptions
        self._unit_of_work = unit_of_work

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, description_id: uuid.UUID
    ) -> None:
        # Bloqueado como el PUT de la foto: no borra un texto que otra persona
        # acaba de reemplazar (RN-54, RN-91).
        access = writer_access(
            member_access(self._albums, album_id, user_id, for_update=True)
        )
        description = find_description(
            self._descriptions, access.album.id, description_id
        )
        if not description.can_be_deleted_by(user_id, access.role):
            raise AlbumPermissionDeniedError
        self._descriptions.delete(description.album_id, description.id)
        self._unit_of_work.commit()
