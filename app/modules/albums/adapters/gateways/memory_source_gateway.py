"""MemorySourceGateway con SQLAlchemy: fotos y textos pedidos de un álbum.

Una consulta para las fotos (con su texto, si tiene) y otra para los textos
sueltos. Ambas filtran por el álbum: un id de otro álbum no vuelve (D60).
"""

import uuid
from collections.abc import Collection

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.orm_models import (
    DescriptionRecord,
    PhotoRecord,
)
from app.modules.albums.use_cases.memory_sources import SourcePhoto, SourceText


class SqlMemorySourceGateway:
    def __init__(self, session: Session) -> None:
        self._session = session

    def photos_with_text(
        self, album_id: uuid.UUID, photo_ids: Collection[uuid.UUID]
    ) -> list[SourcePhoto]:
        query = (
            select(
                PhotoRecord.id,
                PhotoRecord.file_key,
                DescriptionRecord.id,
                DescriptionRecord.text,
            )
            .outerjoin(
                DescriptionRecord,
                and_(
                    DescriptionRecord.photo_id == PhotoRecord.id,
                    DescriptionRecord.album_id == PhotoRecord.album_id,
                ),
            )
            .where(PhotoRecord.album_id == album_id, PhotoRecord.id.in_(photo_ids))
        )
        return [
            SourcePhoto(photo_id, file_key, description_id, text)
            for photo_id, file_key, description_id, text in self._session.execute(query)
        ]

    def standalone_texts(
        self, album_id: uuid.UUID, description_ids: Collection[uuid.UUID]
    ) -> list[SourceText]:
        query = select(DescriptionRecord.id, DescriptionRecord.text).where(
            DescriptionRecord.album_id == album_id,
            DescriptionRecord.photo_id.is_(None),
            DescriptionRecord.id.in_(description_ids),
        )
        return [
            SourceText(description_id, text)
            for description_id, text in self._session.execute(query)
        ]
