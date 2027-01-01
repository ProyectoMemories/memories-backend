"""SqlDescriptionGateway y el texto dentro de la foto, contra PostgreSQL real (A5).

Reglas: RN-15, RN-36, RN-64, RNF-02; D60, D106 (P3 a P5).
"""

import uuid
from collections.abc import Iterator
from datetime import timedelta

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.album_gateway import SqlAlbumGateway
from app.modules.albums.adapters.gateways.description_gateway import (
    SqlDescriptionGateway,
)
from app.modules.albums.adapters.gateways.photo_gateway import SqlPhotoGateway
from app.modules.albums.entities.album import Album
from app.modules.albums.entities.description import Description
from app.modules.albums.entities.photo import Photo
from app.modules.albums.use_cases.description_ports import DescriptionCursor
from tests.modules.albums.adapters.gateways.test_photo_gateway import (
    NOW,
    _album,
    _photo,
    _user,
)


@pytest.fixture
def session(migrated_db: str, database_url: str) -> Iterator[Session]:
    """Una sesión cuyos cambios se descartan al terminar."""
    engine = create_engine(database_url)
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as db:
            yield db
        transaction.rollback()
    engine.dispose()


@pytest.fixture
def gateway(session: Session) -> SqlDescriptionGateway:
    return SqlDescriptionGateway(session)


@pytest.fixture
def photos(session: Session) -> SqlPhotoGateway:
    return SqlPhotoGateway(session)


@pytest.fixture
def ana(session: Session) -> uuid.UUID:
    return _user(session, "ana")


@pytest.fixture
def album(session: Session, ana: uuid.UUID) -> Album:
    return _album(session, ana)


@pytest.fixture
def photo(photos: SqlPhotoGateway, album: Album, ana: uuid.UUID) -> Photo:
    return _photo(photos, album, ana)


def _write(
    gateway: SqlDescriptionGateway,
    album: Album,
    by: uuid.UUID,
    words: str = "Un día de playa",
    minutes: int = 0,
) -> Description:
    description = Description.write(
        album_id=album.id,
        written_by=by,
        text=words,
        now=NOW + timedelta(minutes=minutes),
    )
    gateway.add(description)
    return description


def _on_photo(album: Album, photo: Photo, by: uuid.UUID, words: str) -> Description:
    return Description.write(
        album_id=album.id, written_by=by, text=words, now=NOW, photo_id=photo.id
    )


def test_guarda_y_lee_un_texto_suelto_con_su_autor(
    gateway: SqlDescriptionGateway, album: Album, ana: uuid.UUID
) -> None:
    written = _write(gateway, album, ana)

    assert gateway.find(album.id, written.id) == written
    view = gateway.view(album.id, written.id)
    assert view is not None
    assert view.description.text == "Un día de playa"
    assert view.author is not None
    assert view.author.username == "ana"


def test_no_encuentra_el_texto_desde_otro_album(
    session: Session, gateway: SqlDescriptionGateway, album: Album, ana: uuid.UUID
) -> None:
    written = _write(gateway, album, ana)
    other = _album(session, ana)

    assert gateway.find(other.id, written.id) is None
    assert gateway.view(other.id, written.id) is None
    gateway.delete(other.id, written.id)
    assert gateway.find(album.id, written.id) is not None


def test_lista_las_sueltas_de_la_primera_escrita_en_paginas(
    gateway: SqlDescriptionGateway,
    photos: SqlPhotoGateway,
    album: Album,
    photo: Photo,
    ana: uuid.UUID,
) -> None:
    # Sin ordenar, del primero al último que se escribió (RN-94, Pt2).
    old = _write(gateway, album, ana, "Primero", minutes=0)
    middle = _write(gateway, album, ana, "Segundo", minutes=1)
    new = _write(gateway, album, ana, "Tercero", minutes=2)
    gateway.put_on_photo(_on_photo(album, photo, ana, "De la foto"))

    page1 = gateway.list_standalone(album.id, 2, None)
    page2 = gateway.list_standalone(album.id, 2, DescriptionCursor.after(page1[-1], 0))

    ids = [view.description.id for view in page1 + page2]
    assert ids == [old.id, middle.id, new.id]
    assert [view.position for view in page1 + page2] == [1, 2, 3]
    assert gateway.count_standalone(album.id) == 3


def test_el_texto_de_una_foto_no_tiene_lugar(
    gateway: SqlDescriptionGateway, album: Album, photo: Photo, ana: uuid.UUID
) -> None:
    gateway.put_on_photo(_on_photo(album, photo, ana, "De la foto"))

    own = gateway.of_photo(album.id, photo.id)
    assert own is not None
    view = gateway.view(album.id, own.id)
    assert view is not None and view.position is None
    assert gateway.standalone_ids(album.id) == []


def test_arrange_reescribe_el_orden_y_el_nuevo_va_al_final(
    session: Session,
    gateway: SqlDescriptionGateway,
    album: Album,
    photo: Photo,
    ana: uuid.UUID,
) -> None:
    first = _write(gateway, album, ana, "A")
    second = _write(gateway, album, ana, "B")
    third = _write(gateway, album, ana, "C")
    gateway.put_on_photo(_on_photo(album, photo, ana, "De la foto"))
    assert set(gateway.standalone_ids(album.id)) == {first.id, second.id, third.id}

    # Intercambia todas las posiciones en una sola sentencia (diferible).
    gateway.arrange(album.id, [third.id, first.id, second.id])
    late = _write(gateway, album, ana, "D")

    listed = gateway.list_standalone(album.id, 30, None)
    assert [view.description.id for view in listed] == [
        third.id,
        first.id,
        second.id,
        late.id,
    ]
    assert [view.position for view in listed] == [1, 2, 3, 4]


def test_arrange_no_toca_otro_album(
    session: Session, gateway: SqlDescriptionGateway, album: Album, ana: uuid.UUID
) -> None:
    mine = _write(gateway, album, ana, "Mío")
    other_album = _album(session, ana)
    other = _write(gateway, other_album, ana, "De otro")

    gateway.arrange(album.id, [other.id, mine.id])

    [view] = gateway.list_standalone(other_album.id, 30, None)
    assert view.position == 1


def test_la_lista_no_trae_textos_de_otro_album(
    session: Session, gateway: SqlDescriptionGateway, album: Album, ana: uuid.UUID
) -> None:
    _write(gateway, _album(session, ana), ana)

    assert gateway.list_standalone(album.id, 30, None) == []
    assert gateway.count_standalone(album.id) == 0


def test_el_texto_de_la_foto_se_reemplaza_sin_duplicarse(
    session: Session,
    gateway: SqlDescriptionGateway,
    album: Album,
    photo: Photo,
    ana: uuid.UUID,
) -> None:
    luis = _user(session, "luis")
    gateway.put_on_photo(_on_photo(album, photo, ana, "Primero"))
    first = gateway.of_photo(album.id, photo.id)
    gateway.put_on_photo(_on_photo(album, photo, luis, "Otro texto"))

    second = gateway.of_photo(album.id, photo.id)
    assert first is not None
    assert second is not None
    assert second.id == first.id  # el mismo texto, con otro contenido y autor
    assert (second.text, second.written_by) == ("Otro texto", luis)
    count = session.scalar(text("SELECT count(*) FROM description"))
    assert count == 1


def test_cambiar_el_texto(
    gateway: SqlDescriptionGateway, album: Album, ana: uuid.UUID
) -> None:
    written = _write(gateway, album, ana)

    gateway.change_text(written.corrected("Corregido"))

    found = gateway.find(album.id, written.id)
    assert found is not None
    assert found.text == "Corregido"


def test_sin_la_cuenta_que_lo_escribio_el_autor_queda_vacio(
    session: Session, gateway: SqlDescriptionGateway, album: Album
) -> None:
    luis = _user(session, "luis")
    written = _write(gateway, album, luis)
    session.execute(text("DELETE FROM app_user WHERE id = :id"), {"id": luis})

    view = gateway.view(album.id, written.id)

    assert view is not None
    assert view.author is None
    assert view.description.written_by is None


def test_borrar_la_foto_borra_su_texto(
    gateway: SqlDescriptionGateway,
    photos: SqlPhotoGateway,
    album: Album,
    photo: Photo,
    ana: uuid.UUID,
) -> None:
    gateway.put_on_photo(_on_photo(album, photo, ana, "De la foto"))

    photos.delete(album.id, photo.id)

    assert gateway.of_photo(album.id, photo.id) is None  # RN-64


def test_la_foto_trae_su_texto_con_su_autor(
    session: Session,
    gateway: SqlDescriptionGateway,
    photos: SqlPhotoGateway,
    album: Album,
    photo: Photo,
    ana: uuid.UUID,
) -> None:
    luis = _user(session, "luis")
    plain = _photo(photos, album, ana)
    gateway.put_on_photo(_on_photo(album, photo, luis, "De la foto"))

    view = photos.view(album.id, photo.id)
    listed = {item.photo.id: item for item in photos.list_of(album.id, 30, None)}

    assert view is not None
    assert view.description is not None
    assert view.description.description.text == "De la foto"
    assert view.description.author is not None
    assert view.description.author.username == "luis"
    assert view.uploader is not None
    assert view.uploader.username == "ana"  # los dos alias no se mezclan
    assert listed[photo.id].description == view.description
    assert listed[plain.id].description is None


def test_la_lista_de_fotos_con_textos_es_una_sola_consulta(
    session: Session,
    gateway: SqlDescriptionGateway,
    photos: SqlPhotoGateway,
    album: Album,
    ana: uuid.UUID,
) -> None:
    for number in range(5):
        item = _photo(photos, album, ana)
        gateway.put_on_photo(_on_photo(album, item, ana, f"Texto {number}"))
    statements: list[str] = []

    def count(*args: object) -> None:
        statements.append(str(args[2]))

    engine = session.get_bind()
    event.listen(engine, "before_cursor_execute", count)
    try:
        listed = photos.list_of(album.id, 30, None)
    finally:
        event.remove(engine, "before_cursor_execute", count)

    assert len(listed) == 5
    assert all(view.description is not None for view in listed)
    assert len(statements) == 1  # sin una consulta por foto (P5)


def test_borrar_el_album_borra_sus_textos(
    session: Session,
    gateway: SqlDescriptionGateway,
    photo: Photo,
    album: Album,
    ana: uuid.UUID,
) -> None:
    written = _write(gateway, album, ana)
    gateway.put_on_photo(_on_photo(album, photo, ana, "De la foto"))

    SqlAlbumGateway(session).delete(album.id, ana)

    assert gateway.find(album.id, written.id) is None
    assert session.scalar(text("SELECT count(*) FROM description")) == 0
