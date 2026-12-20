"""PhotoGateway con SQLAlchemy sobre photo (A4a, A4b, A4e).

Toda lectura filtra por el álbum: el caso de uso ya revisó que la cuenta es
dueña o miembro de ese álbum (D60, RNF-02).
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import (
    CompoundSelect,
    Integer,
    Row,
    Select,
    Uuid,
    cast,
    column,
    delete,
    func,
    select,
    tuple_,
    union_all,
    update,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.orm_models import (
    AlbumRecord,
    PersonRecord,
    PhotoRecord,
)
from app.modules.albums.entities.album import PhotoOrder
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

# Los valores de PhotoCursor que forman cada orden (RN-87) y si va de menor a
# mayor. El id desempata: dos fotos pueden tener la misma fecha y hora.
_BY_DATE = ("taken_on", "created_at", "photo_id")
_COLUMNS = {
    "taken_on": PhotoRecord.taken_on,
    "created_at": PhotoRecord.created_at,
    "photo_id": PhotoRecord.id,
    "position": PhotoRecord.position,
}
_SORTS: dict[PhotoOrder, tuple[tuple[str, ...], bool]] = {
    PhotoOrder.TAKEN_DESC: (_BY_DATE, False),
    PhotoOrder.TAKEN_ASC: (_BY_DATE, True),
    PhotoOrder.UPLOADED_DESC: (("created_at", "photo_id"), False),
    PhotoOrder.CUSTOM: (("position",), True),
}

ViewRow = Row[PhotoRecord, str | None, str | None, str | None]


class SqlPhotoGateway:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, photo: Photo) -> None:
        last = self._session.scalar(
            select(func.max(PhotoRecord.position)).where(
                PhotoRecord.album_id == photo.album_id
            )
        )
        self._session.add(_to_record(photo, position=(last or 0) + 1))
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
        self,
        album_id: uuid.UUID,
        order: PhotoOrder,
        limit: int,
        after: PhotoCursor | None,
    ) -> list[PhotoView]:
        names, ascending = _SORTS[order]
        columns = [_COLUMNS[name] for name in names]
        query = _views().where(PhotoRecord.album_id == album_id)
        if after is not None:
            # Sigue después de donde quedó la página anterior, sin OFFSET.
            here = tuple_(*columns)
            last = tuple_(*(getattr(after, name) for name in names))
            query = query.where(here > last if ascending else here < last)
        query = query.order_by(
            *(item.asc() if ascending else item.desc() for item in columns)
        ).limit(limit)
        return [_to_view(row) for row in self._session.execute(query)]

    def ids_of_album(self, album_id: uuid.UUID) -> list[uuid.UUID]:
        query = select(PhotoRecord.id).where(PhotoRecord.album_id == album_id)
        return list(self._session.scalars(query))

    def arrange(self, album_id: uuid.UUID, photo_ids: Sequence[uuid.UUID]) -> None:
        # Un solo UPDATE: uq_photo_album_position se revisa al final de la
        # sentencia, así que intercambiar posiciones no choca.
        wanted = (
            func.unnest(cast(list(photo_ids), ARRAY(Uuid)))
            .table_valued(column("id", Uuid), with_ordinality="place", name="wanted")
            .render_derived()
        )
        place = cast(wanted.c.place, Integer)
        self._session.execute(
            update(PhotoRecord)
            .where(
                PhotoRecord.album_id == album_id,
                PhotoRecord.id == wanted.c.id,
                PhotoRecord.position != place,
            )
            .values(position=place)
            .execution_options(synchronize_session=False)
        )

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
    return PhotoView(_to_entity(record), uploader, record.position)


def _to_record(photo: Photo, *, position: int) -> PhotoRecord:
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
        position=position,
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
