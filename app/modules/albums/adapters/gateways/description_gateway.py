"""DescriptionGateway con SQLAlchemy sobre description (A5).

Toda lectura filtra por el álbum: el caso de uso ya revisó que la cuenta es
miembro de ese álbum (D60, RNF-02).
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import Integer, Uuid, cast, column, delete, func, select, update
from sqlalchemy.dialects.postgresql import ARRAY, insert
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
        record = to_record(description)
        if description.photo_id is None:
            # Al final (RN-94). El caso de uso ya bloqueó el álbum: nadie más
            # toma este mismo número.
            last = self._session.scalar(
                select(func.max(DescriptionRecord.position)).where(
                    DescriptionRecord.album_id == description.album_id
                )
            )
            record.position = (last or 0) + 1
        self._session.add(record)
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
        # Por posición (RN-94): uq_description_album_position es el índice.
        # Sigue después de donde quedó la página anterior, sin OFFSET.
        query = views().where(
            DescriptionRecord.album_id == album_id,
            DescriptionRecord.photo_id.is_(None),
        )
        if after is not None:
            query = query.where(DescriptionRecord.position > after.position)
        query = query.order_by(DescriptionRecord.position).limit(limit)
        return [to_view(row) for row in self._session.execute(query)]

    def standalone_ids(self, album_id: uuid.UUID) -> list[uuid.UUID]:
        query = select(DescriptionRecord.id).where(
            DescriptionRecord.album_id == album_id,
            DescriptionRecord.photo_id.is_(None),
        )
        return list(self._session.scalars(query))

    def arrange(
        self, album_id: uuid.UUID, description_ids: Sequence[uuid.UUID]
    ) -> None:
        # Un solo UPDATE, como las fotos: uq_description_album_position es
        # diferible y se revisa al final de la sentencia.
        wanted = (
            func.unnest(cast(list(description_ids), ARRAY(Uuid)))
            .table_valued(column("id", Uuid), with_ordinality="place", name="wanted")
            .render_derived()
        )
        place = cast(wanted.c.place, Integer)
        self._session.execute(
            update(DescriptionRecord)
            .where(
                DescriptionRecord.album_id == album_id,
                DescriptionRecord.photo_id.is_(None),
                DescriptionRecord.id == wanted.c.id,
                DescriptionRecord.position != place,
            )
            .values(position=place)
            .execution_options(synchronize_session=False)
        )
        self._session.expire_all()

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
