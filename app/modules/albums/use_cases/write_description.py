"""Caso de uso: escribir un texto suelto en el álbum (HU-35, RF-10, RN-54)."""

import uuid

from app.modules.albums.entities.description import (
    Description,
    can_write_descriptions,
)
from app.modules.albums.entities.errors import AlbumPermissionDeniedError
from app.modules.albums.use_cases.description_access import find_view, shown_to
from app.modules.albums.use_cases.description_ports import (
    DescriptionGateway,
    DescriptionView,
)
from app.modules.albums.use_cases.owner_access import member_access
from app.modules.albums.use_cases.ports import AlbumGateway
from app.shared.entities.clock import Clock
from app.shared.use_cases.ports import UnitOfWork


class WriteDescription:
    def __init__(
        self,
        albums: AlbumGateway,
        descriptions: DescriptionGateway,
        unit_of_work: UnitOfWork,
        clock: Clock,
    ) -> None:
        self._albums = albums
        self._descriptions = descriptions
        self._unit_of_work = unit_of_work
        self._clock = clock

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, text: str
    ) -> DescriptionView:
        # Con el álbum bloqueado: el texto toma el último lugar y nadie
        # ordena a la vez (RN-94, Pt2 de A5b).
        access = member_access(self._albums, album_id, user_id, for_update=True)
        if not can_write_descriptions(access.role):
            raise AlbumPermissionDeniedError
        description = Description.write(
            album_id=access.album.id, written_by=user_id, text=text, now=self._clock()
        )
        self._descriptions.add(description)
        self._unit_of_work.commit()
        view = find_view(self._descriptions, description.album_id, description.id)
        return shown_to(view, user_id, access.role)
