"""TagGateway con SQLAlchemy sobre tag y album_tag (A2, RF-29).

La tabla tag es de todos: una fila por palabra. Borrar las que nadie usa
(RN-74) lo hace el trigger delete_unused_tag de la base (D94), no este código.
El caso de uso ya revisó el acceso al álbum con AlbumGateway.find_for_user.
"""

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.orm_models import AlbumTagRecord, TagRecord
from app.modules.albums.entities.errors import InvalidTagError
from app.modules.albums.entities.tag import AlbumTag, TagName
from app.shared.entities.ids import new_id

_FOREIGN_KEY_VIOLATION = "23503"
_CHECK_VIOLATION = "23514"


class SqlTagGateway:
    def __init__(self, session: Session) -> None:
        self._session = session

    def tags_of(self, album_id: uuid.UUID) -> list[AlbumTag]:
        rows = self._session.execute(
            select(TagRecord.name, AlbumTagRecord.added_by)
            .join(AlbumTagRecord, AlbumTagRecord.tag_id == TagRecord.id)
            .where(AlbumTagRecord.album_id == album_id)
            .order_by(TagRecord.name)
        )
        return [AlbumTag(TagName(name), added_by) for name, added_by in rows]

    def add(self, album_id: uuid.UUID, name: TagName, added_by: uuid.UUID) -> None:
        # _tag_id bloquea la fila, así que el trigger de otra petición no
        # debería borrarla antes del commit. Si aun así la clave foránea falla,
        # se reintenta una vez y la etiqueta se vuelve a crear (spec §7.5).
        for attempt in range(2):
            try:
                with self._session.begin_nested():
                    self._put(album_id, self._tag_id(name), added_by)
                return
            except IntegrityError as error:
                code = getattr(error.orig, "sqlstate", None)
                if code == _CHECK_VIOLATION:
                    # lower() de Python y de PostgreSQL no coinciden en esta letra.
                    raise InvalidTagError from error
                if attempt or code != _FOREIGN_KEY_VIOLATION:
                    raise

    def remove(
        self, album_id: uuid.UUID, name: TagName, *, added_by: uuid.UUID | None = None
    ) -> None:
        # lower(name) usa el índice uq_tag_name_ci; name = … recorrería la tabla.
        tag_id = select(TagRecord.id).where(func.lower(TagRecord.name) == name.value)
        statement = delete(AlbumTagRecord).where(
            AlbumTagRecord.album_id == album_id,
            AlbumTagRecord.tag_id == tag_id.scalar_subquery(),
        )
        if added_by is not None:
            statement = statement.where(AlbumTagRecord.added_by == added_by)
        self._session.execute(statement)

    def _tag_id(self, name: TagName) -> uuid.UUID:
        # Una sola sentencia que crea o reusa la fila y la bloquea hasta el
        # commit: si otra petición quita la última a la vez, su trigger espera
        # y no la borra. Leer el id aparte daría NoResultFound si se borra entre
        # el INSERT y el SELECT.
        statement = (
            insert(TagRecord)
            .values(id=new_id(), name=name.value)
            .on_conflict_do_update(
                index_elements=[func.lower(TagRecord.name)],
                set_={"name": name.value},
            )
            .returning(TagRecord.id)
        )
        tag_id: uuid.UUID = self._session.scalars(statement).one()
        return tag_id

    def _put(self, album_id: uuid.UUID, tag_id: uuid.UUID, added_by: uuid.UUID) -> None:
        # Si el álbum ya la tiene, no cambia quién la puso.
        self._session.execute(
            insert(AlbumTagRecord)
            .values(album_id=album_id, tag_id=tag_id, added_by=added_by)
            .on_conflict_do_nothing()
        )
