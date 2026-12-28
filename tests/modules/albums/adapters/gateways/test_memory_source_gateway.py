"""SqlMemorySourceGateway contra PostgreSQL real (spec memories, design §4).

Lo pedido vuelve solo si es de este álbum (D60, RNF-02).
"""

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.description_gateway import (
    SqlDescriptionGateway,
)
from app.modules.albums.adapters.gateways.memory_source_gateway import (
    SqlMemorySourceGateway,
)
from app.modules.albums.adapters.gateways.photo_gateway import SqlPhotoGateway
from app.modules.albums.entities.album import Album
from app.modules.albums.entities.description import Description
from app.modules.albums.use_cases.memory_sources import SourcePhoto, SourceText
from tests.modules.albums.adapters.gateways.test_photo_gateway import (
    NOW,
    _album,
    _photo,
    _user,
)


@pytest.fixture
def session(migrated_db: str, database_url: str) -> Iterator[Session]:
    engine = create_engine(database_url)
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as db:
            yield db
        transaction.rollback()
    engine.dispose()


@pytest.fixture
def ana(session: Session) -> uuid.UUID:
    return _user(session, "ana")


@pytest.fixture
def album(session: Session, ana: uuid.UUID) -> Album:
    return _album(session, ana)


def _text(
    session: Session,
    album: Album,
    by: uuid.UUID,
    words: str,
    photo_id: uuid.UUID | None,
) -> Description:
    description = Description.write(
        album_id=album.id, written_by=by, text=words, now=NOW, photo_id=photo_id
    )
    descriptions = SqlDescriptionGateway(session)
    if photo_id is None:
        descriptions.add(description)
    else:
        descriptions.put_on_photo(description)
    return description


def test_fotos_con_y_sin_texto(session: Session, album: Album, ana: uuid.UUID) -> None:
    photos = SqlPhotoGateway(session)
    with_text = _photo(photos, album, ana)
    without = _photo(photos, album, ana)
    text = _text(session, album, ana, "Llegamos al amanecer.", with_text.id)

    found = SqlMemorySourceGateway(session).photos_with_text(
        album.id, [with_text.id, without.id]
    )

    assert sorted(found, key=lambda p: p.id) == sorted(
        [
            SourcePhoto(with_text.id, with_text.file_key, text.id, text.text),
            SourcePhoto(without.id, without.file_key, None, None),
        ],
        key=lambda p: p.id,
    )


def test_solo_textos_sueltos(session: Session, album: Album, ana: uuid.UUID) -> None:
    photo = _photo(SqlPhotoGateway(session), album, ana)
    loose = _text(session, album, ana, "Fue el mejor viaje.", None)
    of_photo = _text(session, album, ana, "De la foto.", photo.id)

    found = SqlMemorySourceGateway(session).standalone_texts(
        album.id, [loose.id, of_photo.id]
    )

    assert found == [SourceText(loose.id, "Fue el mejor viaje.")]


def test_nada_de_otro_album(session: Session, album: Album, ana: uuid.UUID) -> None:
    other = _album(session, ana)
    photo = _photo(SqlPhotoGateway(session), other, ana)
    loose = _text(session, other, ana, "Ajeno.", None)
    gateway = SqlMemorySourceGateway(session)

    assert gateway.photos_with_text(album.id, [photo.id]) == []
    assert gateway.standalone_texts(album.id, [loose.id]) == []
