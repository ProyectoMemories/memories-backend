"""DescriptionGateway con SQLAlchemy sobre description (A5).

Toda lectura filtra por el álbum: el caso de uso ya revisó que la cuenta es
miembro de ese álbum (D60, RNF-02).
"""

import uuid

from sqlalchemy import delete, func, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.description_rows import (
    columns,
    to_description,
    to_record,
    to_view,
    views,
)
from app.modules.albums.adapters.gateways.orm_models import DescriptionRecord
from app.modules.albums.entities.description import Description
from app.modules.albums.use_cases.description_ports import (
    DescriptionCursor,
    DescriptionView,
)


class SqlDescriptionGateway:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, description: Description) -> None:
        self._session.add(to_record(description))
        self._session.flush()

    def find(
        self, album_id: uuid.UUID, description_id: uuid.UUID
    ) -> Description | None:
        record = self._session.scalars(
            select(DescriptionRecord).where(
                DescriptionRecord.id == description_id,
                DescriptionRecord.album_id == album_id,
            )
        ).one_or_none()
        return to_description(record) if record else None

    def of_photo(self, album_id: uuid.UUID, photo_id: uuid.UUID) -> Description | None:
        record = self._session.scalars(
            select(DescriptionRecord).where(
                DescriptionRecord.photo_id == photo_id,
                DescriptionRecord.album_id == album_id,
            )
        ).one_or_none()
        return to_description(record) if record else None

    def view(
        self, album_id: uuid.UUID, description_id: uuid.UUID
    ) -> DescriptionView | None:
        query = views().where(
            DescriptionRecord.id == description_id,
            DescriptionRecord.album_id == album_id,
        )
        row = self._session.execute(query).one_or_none()
        return to_view(row) if row else None

    def list_standalone(
        self, album_id: uuid.UUID, limit: int, after: DescriptionCursor | None
    ) -> list[DescriptionView]:
        # ix_description_album (album_id, created_at); el id desempata.
        query = views().where(
            DescriptionRecord.album_id == album_id,
            DescriptionRecord.photo_id.is_(None),
        )
        if after is not None:
            query = query.where(
                tuple_(DescriptionRecord.created_at, DescriptionRecord.id)
                < tuple_(after.created_at, after.id)
            )
        query = query.order_by(
            DescriptionRecord.created_at.desc(), DescriptionRecord.id.desc()
        ).limit(limit)
        return [to_view(row) for row in self._session.execute(query)]

    def count_standalone(self, album_id: uuid.UUID) -> int:
        query = select(func.count()).where(
            DescriptionRecord.album_id == album_id,
            DescriptionRecord.photo_id.is_(None),
        )
        return self._session.scalar(query) or 0

    def put_on_photo(self, description: Description) -> None:
        # Un solo INSERT … ON CONFLICT: dos pedidos a la vez no dan 500. Si ya
        # había texto, se queda su id y su created_at; updated_at lo pone el
        # trigger. expire_all: la sesión no expira al confirmar y el SQL directo
        # no la avisa, así la lectura siguiente trae lo guardado.
        new = insert(DescriptionRecord).values(**columns(description))
        self._session.execute(
            new.on_conflict_do_update(
                constraint="uq_description_photo",
                set_={"text": new.excluded.text, "written_by": new.excluded.written_by},
            ).execution_options(synchronize_session=False)
        )
        self._session.expire_all()

    def change_text(self, description: Description) -> None:
        self._session.execute(
            update(DescriptionRecord)
            .where(
                DescriptionRecord.id == description.id,
                DescriptionRecord.album_id == description.album_id,
            )
            .values(text=description.text)
            .execution_options(synchronize_session=False)
        )
        self._session.expire_all()

    def delete(self, album_id: uuid.UUID, description_id: uuid.UUID) -> None:
        self._session.execute(
            delete(DescriptionRecord)
            .where(
                DescriptionRecord.id == description_id,
                DescriptionRecord.album_id == album_id,
            )
            .execution_options(synchronize_session=False)
        )
