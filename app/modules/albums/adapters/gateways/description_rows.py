"""La descripción con su autor y sus conversiones (A5).

Los usan el gateway de descripciones y el de fotos, que junta el texto de cada
foto en la misma consulta (P5).
"""

from sqlalchemy import Row, Select, select
from sqlalchemy.orm import aliased

from app.modules.albums.adapters.gateways.orm_models import (
    DescriptionRecord,
    PersonRecord,
)
from app.modules.albums.entities.description import Description
from app.modules.albums.use_cases.description_ports import (
    DescriptionAuthor,
    DescriptionView,
)

# Otro alias de app_user: la lista de fotos ya junta al que subió la foto.
Author = aliased(PersonRecord, name="description_author")
ViewRow = Row[DescriptionRecord, str | None, str | None, str | None]


def views() -> Select[DescriptionRecord, str | None, str | None, str | None]:
    return select(
        DescriptionRecord, Author.first_name, Author.paternal_surname, Author.username
    ).outerjoin(Author, Author.id == DescriptionRecord.written_by)


def to_view(row: ViewRow) -> DescriptionView:
    record, first_name, paternal_surname, username = row
    return description_view(record, first_name, paternal_surname, username)


def description_view(
    record: DescriptionRecord,
    first_name: str | None,
    paternal_surname: str | None,
    username: str | None,
) -> DescriptionView:
    """Sin cuenta (RN-15) el autor queda en None."""
    author = (
        DescriptionAuthor(first_name, paternal_surname or "", username or "")
        if first_name is not None
        else None
    )
    return DescriptionView(to_description(record), author, position=record.position)


def columns(description: Description) -> dict[str, object]:
    return {
        "id": description.id,
        "album_id": description.album_id,
        "photo_id": description.photo_id,
        "written_by": description.written_by,
        "text": description.text,
        "created_at": description.created_at,
        "updated_at": description.updated_at,
    }


def to_record(description: Description) -> DescriptionRecord:
    return DescriptionRecord(**columns(description))


def to_description(record: DescriptionRecord) -> Description:
    return Description(
        id=record.id,
        album_id=record.album_id,
        photo_id=record.photo_id,
        written_by=record.written_by,
        text=record.text,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )
