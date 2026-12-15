"""PhotoGateway con SQLAlchemy sobre photo (A4a).

Toda lectura filtra por el álbum: el caso de uso ya revisó que la cuenta es
dueña o miembro de ese álbum (D60, RNF-02).
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import CompoundSelect, Row, Select, delete, select, tuple_, union_all
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.orm_models import (
    AlbumRecord,
    PersonRecord,
    PhotoRecord,
)
from app.modules.albums.entities.photo import Photo, PhotoDate, PhotoType
from app.modules.albums.use_cases.photo_ports import PhotoUploader, PhotoView

ViewRow = Row[PhotoRecord, str | None, str | None, str | None]


class SqlPhotoGateway:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, photo: Photo) -> None:
        self._session.add(_to_record(photo))
        self._session.flush()

    def find(self, album_id: uuid.UUID, photo_id: uuid.UUID) -> Photo | None:
        record = self._session.scalars(
            select(PhotoRecord).where(
                PhotoRecord.id == photo_id, PhotoRecord.album_id == album_id
            )
        ).one_or_none()
        return _to_entity(record) if record else None

    def view(self, album_id: uuid.UUID, photo_id: uuid.UUID) -> PhotoView | None:
        query = _views().where(
            PhotoRecord.id == photo_id, PhotoRecord.album_id == album_id
        )
        row = self._session.execute(query).one_or_none()
        return _to_view(row) if row else None

    def list_of(
        self, album_id: uuid.UUID, limit: int, after: uuid.UUID | None
    ) -> list[PhotoView]:
        order = (PhotoRecord.taken_on, PhotoRecord.created_at, PhotoRecord.id)
        query = _views().where(PhotoRecord.album_id == album_id)
        if after is not None:
            # El cursor es la última foto de la página anterior: se sigue
            # después de ella en el mismo orden, sin OFFSET.
            last = (
                select(*order)
                .where(PhotoRecord.id == after, PhotoRecord.album_id == album_id)
                .subquery()
            )
            query = query.where(tuple_(*order) < tuple_(*last.c))
        query = query.order_by(*(column.desc() for column in order)).limit(limit)
        return [_to_view(row) for row in self._session.execute(query)]

    def delete(self, photo_id: uuid.UUID) -> None:
        # Si era la portada, fk_album_cover_photo deja cover_photo_id en NULL.
        self._session.execute(
            delete(PhotoRecord)
            .where(PhotoRecord.id == photo_id)
            .execution_options(synchronize_session=False)
        )

    def keys_of_album(self, album_id: uuid.UUID) -> list[str]:
        rows = self._session.execute(
            select(PhotoRecord.file_key, PhotoRecord.thumbnail_key).where(
                PhotoRecord.album_id == album_id
            )
        )
        return [
            key for file_key, thumbnail_key in rows for key in (file_key, thumbnail_key)
        ]

    def known_keys(self, keys: Sequence[str]) -> set[str]:
        if not keys:
            return set()
        in_use: CompoundSelect[str] = union_all(
            select(PhotoRecord.file_key).where(PhotoRecord.file_key.in_(keys)),
            select(PhotoRecord.thumbnail_key).where(
                PhotoRecord.thumbnail_key.in_(keys)
            ),
            select(AlbumRecord.cover_upload_key).where(
                AlbumRecord.cover_upload_key.in_(keys)
            ),
        )
        return set(self._session.scalars(select(in_use.subquery())))


def _views() -> Select[PhotoRecord, str | None, str | None, str | None]:
    """La foto con quién la subió; sin cuenta (RN-15) el autor queda en None."""
    return select(
        PhotoRecord,
        PersonRecord.first_name,
        PersonRecord.paternal_surname,
        PersonRecord.username,
    ).outerjoin(PersonRecord, PersonRecord.id == PhotoRecord.uploaded_by)


def _to_view(row: ViewRow) -> PhotoView:
    record, first_name, paternal_surname, username = row
    uploader = (
        PhotoUploader(first_name, paternal_surname or "", username or "")
        if first_name is not None
        else None
    )
    return PhotoView(_to_entity(record), uploader)


def _to_record(photo: Photo) -> PhotoRecord:
    return PhotoRecord(
        id=photo.id,
        album_id=photo.album_id,
        uploaded_by=photo.uploaded_by,
        file_key=photo.file_key,
        thumbnail_key=photo.thumbnail_key,
        mime_type=photo.photo_type.value,
        size_bytes=photo.size_bytes,
        width_px=photo.width_px,
        height_px=photo.height_px,
        taken_on=photo.taken_on.value,
        taken_on_day_known=photo.taken_on.day_known,
        created_at=photo.created_at,
    )


def _to_entity(record: PhotoRecord) -> Photo:
    return Photo(
        id=record.id,
        album_id=record.album_id,
        uploaded_by=record.uploaded_by,
        file_key=record.file_key,
        thumbnail_key=record.thumbnail_key,
        photo_type=PhotoType(record.mime_type),
        size_bytes=record.size_bytes,
        width_px=record.width_px,
        height_px=record.height_px,
        taken_on=PhotoDate(record.taken_on, record.taken_on_day_known),
        created_at=record.created_at,
    )
