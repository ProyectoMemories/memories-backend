"""PhotoGateway con SQLAlchemy sobre photo (A4a, A4b).

Toda lectura filtra por el álbum: el caso de uso ya revisó que la cuenta es
dueña o miembro de ese álbum (D60, RNF-02).
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import (
    CompoundSelect,
    Row,
    Select,
    delete,
    select,
    tuple_,
    union_all,
)
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.orm_models import (
    AlbumRecord,
    PersonRecord,
    PhotoRecord,
)
from app.modules.albums.entities.photo import (
    DatePrecision,
    Photo,
    PhotoDate,
    PhotoLocation,
    PhotoType,
)
from app.modules.albums.use_cases.photo_ports import (
    PhotoCursor,
    PhotoUploader,
    PhotoView,
)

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
        self, album_id: uuid.UUID, limit: int, after: PhotoCursor | None
    ) -> list[PhotoView]:
        order = (PhotoRecord.taken_on, PhotoRecord.created_at, PhotoRecord.id)
        query = _views().where(PhotoRecord.album_id == album_id)
        if after is not None:
            # Sigue después de donde quedó la página anterior, sin OFFSET.
            last = (after.taken_on, after.created_at, after.photo_id)
            query = query.where(tuple_(*order) < tuple_(*last))
        query = query.order_by(*(column.desc() for column in order)).limit(limit)
        return [_to_view(row) for row in self._session.execute(query)]

    def update(self, photo: Photo) -> None:
        # Por el ORM y no con UPDATE directo: así la sesión no se queda con la
        # foto vieja y la respuesta trae el cambio. updated_at lo pone el
        # trigger (D64).
        record = self._session.get(PhotoRecord, photo.id)
        if record is None or record.album_id != photo.album_id:
            return
        for name, value in _editable(photo).items():
            setattr(record, name, value)
        self._session.flush()

    def delete(self, album_id: uuid.UUID, photo_id: uuid.UUID) -> None:
        # Si era la portada, fk_album_cover_photo deja cover_photo_id en NULL.
        self._session.execute(
            delete(PhotoRecord)
            .where(PhotoRecord.id == photo_id, PhotoRecord.album_id == album_id)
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
        created_at=photo.created_at,
        **_editable(photo),
    )


def _editable(photo: Photo) -> dict[str, object]:
    location = photo.location
    return {
        "taken_on": photo.taken_on.value,
        "taken_on_precision": photo.taken_on.precision.value,
        "location_name": location.name if location else None,
        "latitude": location.latitude if location else None,
        "longitude": location.longitude if location else None,
    }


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
        taken_on=PhotoDate(record.taken_on, DatePrecision(record.taken_on_precision)),
        created_at=record.created_at,
        location=_location(record),
    )


def _location(record: PhotoRecord) -> PhotoLocation | None:
    if (
        record.location_name is None
        or record.latitude is None
        or record.longitude is None
    ):
        return None
    return PhotoLocation(record.location_name, record.latitude, record.longitude)
