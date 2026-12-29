"""Caso de uso: guardar el orden de los textos sueltos (A5b, HU-47, RF-35,
RN-94, D109)."""

import uuid
from collections.abc import Sequence

from app.modules.albums.entities.errors import AlbumPermissionDeniedError
from app.modules.albums.entities.photo_arrangement import (
    can_arrange_photos,
    check_text_arrangement,
)
from app.modules.albums.use_cases.description_ports import DescriptionGateway
from app.modules.albums.use_cases.owner_access import member_access
from app.modules.albums.use_cases.ports import AlbumGateway
from app.shared.use_cases.ports import UnitOfWork


class ArrangeTexts:
    """Recibe la lista entera, en el orden nuevo (Pt4). Con el álbum
    bloqueado nadie escribe ni borra textos entre que se revisa y se guarda."""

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
        self,
        user_id: uuid.UUID,
        album_id: uuid.UUID,
        description_ids: Sequence[uuid.UUID],
    ) -> None:
        access = member_access(self._albums, album_id, user_id, for_update=True)
        album = access.album
        if not can_arrange_photos(access.role):
            raise AlbumPermissionDeniedError
        check_text_arrangement(
            self._descriptions.standalone_ids(album.id), description_ids
        )
        self._descriptions.arrange(album.id, description_ids)
        # Quien pasa las páginas con un cursor de antes recibe 409 (Pt3).
        self._albums.save(album.texts_arranged())
        self._unit_of_work.commit()
