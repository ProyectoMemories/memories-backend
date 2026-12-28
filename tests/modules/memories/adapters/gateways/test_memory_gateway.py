"""SqlMemoryGateway contra PostgreSQL real (M1).

Reglas: RN-15, RN-26, RN-56, RN-58, RN-59, RNF-02; D37, D60, D108.
"""

import uuid
from collections.abc import Iterator
from datetime import timedelta

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.album_gateway import SqlAlbumGateway
from app.modules.albums.adapters.gateways.description_gateway import (
    SqlDescriptionGateway,
)
from app.modules.albums.adapters.gateways.photo_gateway import SqlPhotoGateway
from app.modules.albums.entities.album import Album
from app.modules.albums.entities.description import Description
from app.modules.albums.entities.photo import Photo
from app.modules.memories.adapters.gateways.memory_gateway import SqlMemoryGateway
from app.modules.memories.entities.memory import (
    ItemKind,
    Memory,
    MemoryItem,
    MemoryOutput,
    MemoryStatus,
    page_file_key,
    thumbnail_key,
)
from app.modules.memories.use_cases.ports import MemoryCursor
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
def gateway(session: Session) -> SqlMemoryGateway:
    return SqlMemoryGateway(session)


@pytest.fixture
def ana(session: Session) -> uuid.UUID:
    return _user(session, "ana")


@pytest.fixture
def album(session: Session, ana: uuid.UUID) -> Album:
    return _album(session, ana)


@pytest.fixture
def photo(session: Session, album: Album, ana: uuid.UUID) -> Photo:
    return _photo(SqlPhotoGateway(session), album, ana)


def _loose_text(session: Session, album: Album, by: uuid.UUID) -> Description:
    written = Description.write(
        album_id=album.id, written_by=by, text="Fue el mejor viaje.", now=NOW
    )
    SqlDescriptionGateway(session).add(written)
    return written


def _generate(
    gateway: SqlMemoryGateway,
    album: Album,
    by: uuid.UUID,
    items: list[MemoryItem],
    minutes: int = 0,
) -> Memory:
    memory = Memory.generate(
        album_id=album.id,
        creator_id=by,
        title="Viaje",
        items=items,
        now=NOW + timedelta(minutes=minutes),
    )
    gateway.add(memory, items)
    return memory


def _photo_item(photo: Photo, position: int = 1) -> MemoryItem:
    return MemoryItem(position, ItemKind.PHOTO, photo.id, None)


def test_guarda_y_lee_con_su_creador_y_sus_conteos(
    session: Session,
    gateway: SqlMemoryGateway,
    album: Album,
    photo: Photo,
    ana: uuid.UUID,
) -> None:
    loose = _loose_text(session, album, ana)
    items = [
        _photo_item(photo, 1),
        MemoryItem(2, ItemKind.DESCRIPTION, None, loose.id),
    ]
    memory = _generate(gateway, album, ana, items)

    view = gateway.view(album.id, memory.id)

    assert view is not None
    assert view.memory == memory
    assert view.memory.output_type is MemoryOutput.BOOK
    assert (view.memory.photo_count, view.memory.text_count) == (1, 1)
    assert view.creator is not None and view.creator.username == "ana"
    assert gateway.items_of(memory.id) == items


def test_desde_otro_album_no_existe(
    session: Session,
    gateway: SqlMemoryGateway,
    album: Album,
    photo: Photo,
    ana: uuid.UUID,
) -> None:
    memory = _generate(gateway, album, ana, [_photo_item(photo)])
    other = _album(session, ana)
    key = page_file_key(memory.id, uuid.uuid4())
    gateway.mark_ready(memory.id, [key], NOW, NOW)

    assert gateway.find(other.id, memory.id) is None
    assert gateway.page_key(other.id, memory.id, 1) is None
    gateway.delete(other.id, memory.id)
    assert gateway.find(album.id, memory.id) is not None


def test_un_elemento_de_otro_album_lo_rechaza_la_base(
    session: Session, gateway: SqlMemoryGateway, album: Album, ana: uuid.UUID
) -> None:
    other = _album(session, ana)
    foreign = _photo(SqlPhotoGateway(session), other, ana)

    with pytest.raises(IntegrityError, match="fk_memory_item_photo"):
        _generate(gateway, album, ana, [_photo_item(foreign)])


def test_lista_del_mas_reciente_en_paginas(
    gateway: SqlMemoryGateway, album: Album, photo: Photo, ana: uuid.UUID
) -> None:
    old = _generate(gateway, album, ana, [_photo_item(photo)], minutes=0)
    middle = _generate(gateway, album, ana, [_photo_item(photo)], minutes=1)
    new = _generate(gateway, album, ana, [_photo_item(photo)], minutes=2)

    first = gateway.list_of(album.id, 2, None)
    second = gateway.list_of(album.id, 2, MemoryCursor.after(first[-1]))

    ids = [view.memory.id for view in first + second]
    assert ids == [new.id, middle.id, old.id]


def test_cuenta_por_creador_y_en_el_album_sin_los_fallidos(
    session: Session,
    gateway: SqlMemoryGateway,
    album: Album,
    photo: Photo,
    ana: uuid.UUID,
) -> None:
    other = _album(session, ana)
    other_photo = _photo(SqlPhotoGateway(session), other, ana)
    failed = _generate(gateway, album, ana, [_photo_item(photo)])
    _generate(gateway, album, ana, [_photo_item(photo)])
    _generate(gateway, other, ana, [_photo_item(other_photo)])
    gateway.mark_failed(failed.id)

    # El tope cuenta todos los que creó, en todos los álbumes (RN-59).
    assert gateway.count_by_creator(ana) == 3
    assert gateway.count_in_album(album.id, NOW) == 1
    # Pasado el plazo, el que sigue generándose ya se ve fallido (P1).
    assert gateway.count_in_album(album.id, NOW + timedelta(minutes=1)) == 0


def test_pasado_el_plazo_no_pasa_a_listo(
    gateway: SqlMemoryGateway, album: Album, photo: Photo, ana: uuid.UUID
) -> None:
    memory = _generate(gateway, album, ana, [_photo_item(photo)])
    key = page_file_key(memory.id, uuid.uuid4())

    late = NOW + timedelta(minutes=1)
    assert not gateway.mark_ready(memory.id, [key], late, late)


def test_listo_guarda_las_paginas_en_orden(
    gateway: SqlMemoryGateway, album: Album, photo: Photo, ana: uuid.UUID
) -> None:
    memory = _generate(gateway, album, ana, [_photo_item(photo)])
    keys = [page_file_key(memory.id, uuid.uuid4()) for _ in range(3)]

    assert gateway.page_key(album.id, memory.id, 1) is None  # todavía no está
    assert gateway.mark_ready(memory.id, keys, NOW, NOW)

    view = gateway.view(album.id, memory.id)
    assert view is not None
    assert view.memory.status is MemoryStatus.READY
    assert view.memory.page_count == 3
    assert gateway.page_key(album.id, memory.id, 2) == keys[1]
    assert gateway.page_key(album.id, memory.id, 4) is None
    assert sorted(gateway.page_keys_of(memory.id)) == sorted(keys)


def test_si_lo_borraron_mientras_se_generaba_no_guarda_paginas(
    gateway: SqlMemoryGateway, album: Album, photo: Photo, ana: uuid.UUID
) -> None:
    memory = _generate(gateway, album, ana, [_photo_item(photo)])
    gateway.delete(album.id, memory.id)

    assert not gateway.mark_ready(
        memory.id, [page_file_key(memory.id, uuid.uuid4())], NOW, NOW
    )


def test_reconoce_las_paginas_y_sus_miniaturas(
    gateway: SqlMemoryGateway, album: Album, photo: Photo, ana: uuid.UUID
) -> None:
    memory = _generate(gateway, album, ana, [_photo_item(photo)])
    key = page_file_key(memory.id, uuid.uuid4())
    gateway.mark_ready(memory.id, [key], NOW, NOW)
    orphan = page_file_key(memory.id, uuid.uuid4())

    found = gateway.known_keys([key, thumbnail_key(key), orphan, thumbnail_key(orphan)])

    assert found == {key, thumbnail_key(key)}
    assert gateway.known_keys([]) == set()


def test_borrar_la_foto_no_cambia_el_recuerdo(
    session: Session,
    gateway: SqlMemoryGateway,
    album: Album,
    photo: Photo,
    ana: uuid.UUID,
) -> None:
    memory = _generate(gateway, album, ana, [_photo_item(photo)])
    gateway.mark_ready(memory.id, [page_file_key(memory.id, uuid.uuid4())], NOW, NOW)

    SqlPhotoGateway(session).delete(album.id, photo.id)

    # RN-58: el elemento pierde la foto, pero el recuerdo sigue con su página.
    assert gateway.items_of(memory.id)[0].photo_id is None
    view = gateway.view(album.id, memory.id)
    assert view is not None and view.memory.page_count == 1


def test_borrar_el_album_borra_sus_recuerdos(
    session: Session,
    gateway: SqlMemoryGateway,
    album: Album,
    photo: Photo,
    ana: uuid.UUID,
) -> None:
    memory = _generate(gateway, album, ana, [_photo_item(photo)])

    SqlAlbumGateway(session).delete(album.id, ana)

    assert gateway.find(album.id, memory.id) is None


def test_sin_cuenta_queda_sin_creador(
    session: Session,
    gateway: SqlMemoryGateway,
    album: Album,
    photo: Photo,
    ana: uuid.UUID,
) -> None:
    luis = _user(session, "luis")
    memory = _generate(gateway, album, luis, [_photo_item(photo)])

    session.execute(text("DELETE FROM app_user WHERE id = :id"), {"id": luis})

    view = gateway.view(album.id, memory.id)
    assert view is not None
    assert view.memory.creator_id is None
    assert view.creator is None
