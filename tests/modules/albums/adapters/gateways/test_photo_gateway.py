"""SqlPhotoGateway y la portada del álbum contra PostgreSQL real (A4a, A4b, A4e).

Reglas: RN-15, RN-23, RN-24, RN-55, RN-62, RN-81, RN-84, RN-87, RN-88, RNF-02;
D60, D64, D97, D98, D103.
"""

import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.album_gateway import SqlAlbumGateway
from app.modules.albums.adapters.gateways.photo_gateway import SqlPhotoGateway
from app.modules.albums.entities.album import (
    Album,
    AlbumCover,
    AlbumDates,
    BaseCategory,
    Category,
    PhotoOrder,
)
from app.modules.albums.entities.photo import (
    DatePrecision,
    ImageFacts,
    Photo,
    PhotoDate,
    PhotoLocation,
    PhotoType,
)
from app.modules.albums.use_cases.photo_ports import PhotoCursor

NOW = datetime(2026, 12, 15, 15, 0, tzinfo=UTC)
FACTS = ImageFacts(PhotoType.JPEG, 800, 600)
BY_DATE = PhotoOrder.TAKEN_DESC
MARCH = PhotoDate(date(2025, 3, 1), DatePrecision.MONTH)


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
def gateway(session: Session) -> SqlPhotoGateway:
    return SqlPhotoGateway(session)


def _user(session: Session, username: str) -> uuid.UUID:
    # Con SQL directo: la cuenta la crea auth, y albums no usa su gateway.
    user_id = uuid.uuid4()
    session.execute(
        text(
            "INSERT INTO app_user (id, username, email, password_hash, first_name,"
            " paternal_surname, birth_date, status, email_verified_at)"
            " VALUES (:id, :username, :email, 'hash', 'Ana', 'Rojas',"
            " '2000-05-17', 'active', now())"
        ),
        {"id": user_id, "username": username, "email": f"{username}@x.pe"},
    )
    return user_id


def _album(session: Session, owner: uuid.UUID) -> Album:
    album = Album.create(
        owner_id=owner,
        name=f"Cusco {uuid.uuid4().hex[:6]}",
        category=Category.of_base(BaseCategory.TRAVEL),
        description=None,
        dates=AlbumDates(),
        now=NOW,
    )
    SqlAlbumGateway(session).add(album)
    return album


def _photo(
    gateway: SqlPhotoGateway,
    album: Album,
    uploader: uuid.UUID,
    taken_on: PhotoDate = MARCH,
    created_at: datetime = NOW,
    location: PhotoLocation | None = None,
) -> Photo:
    photo = Photo.create(
        album_id=album.id,
        uploaded_by=uploader,
        facts=FACTS,
        size_bytes=1000,
        taken_on=taken_on,
        now=created_at,
        location=location,
    )
    gateway.add(photo)
    return photo


@pytest.fixture
def ana(session: Session) -> uuid.UUID:
    return _user(session, "ana")


@pytest.fixture
def album(session: Session, ana: uuid.UUID) -> Album:
    return _album(session, ana)


def test_guarda_y_lee_la_foto_con_su_fecha_y_quien_la_subio(
    gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    photo = _photo(gateway, album, ana)

    assert gateway.find(album.id, photo.id) == photo
    view = gateway.view(album.id, photo.id)
    assert view is not None
    assert view.photo.taken_on == MARCH
    assert view.uploader is not None
    assert view.uploader.username == "ana"


def test_no_encuentra_la_foto_desde_otro_album(
    session: Session, gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    other = _album(session, ana)
    photo = _photo(gateway, album, ana)

    assert gateway.find(other.id, photo.id) is None
    assert gateway.view(other.id, photo.id) is None


def test_sin_la_cuenta_que_la_subio_el_autor_queda_vacio(
    session: Session, gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    luis = _user(session, "luis")
    photo = _photo(gateway, album, luis)
    session.execute(text("DELETE FROM app_user WHERE id = :id"), {"id": luis})

    view = gateway.view(album.id, photo.id)

    assert view is not None
    assert view.uploader is None
    assert view.photo.uploaded_by is None


def test_lista_por_fecha_y_luego_la_ultima_subida_en_paginas(
    gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    old = _photo(gateway, album, ana, PhotoDate(date(2020, 1, 5), DatePrecision.DAY))
    first = _photo(gateway, album, ana, MARCH, NOW)
    second = _photo(gateway, album, ana, MARCH, NOW + timedelta(minutes=1))
    newest = _photo(gateway, album, ana, PhotoDate(date(2026, 1, 9), DatePrecision.DAY))

    page1 = gateway.list_of(album.id, BY_DATE, 2, None)
    page2 = gateway.list_of(album.id, BY_DATE, 2, PhotoCursor.after(page1[-1], BY_DATE))
    page3 = gateway.list_of(album.id, BY_DATE, 2, PhotoCursor.after(page2[-1], BY_DATE))

    ids = [view.photo.id for view in page1 + page2]
    assert ids == [newest.id, second.id, first.id, old.id]
    assert page3 == []


def test_guarda_el_nivel_y_lo_mas_detallado_va_antes(
    gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    # RN-85, HU-27: "2024" es el 1 de enero y "marzo de 2024", el 1 de marzo.
    year = _photo(gateway, album, ana, PhotoDate(date(2024, 1, 1), DatePrecision.YEAR))
    month = _photo(
        gateway, album, ana, PhotoDate(date(2024, 3, 1), DatePrecision.MONTH)
    )
    day = _photo(gateway, album, ana, PhotoDate(date(2024, 3, 12), DatePrecision.DAY))

    views = gateway.list_of(album.id, BY_DATE, 10, None)

    assert [view.photo.id for view in views] == [day.id, month.id, year.id]
    assert [view.photo.taken_on.precision for view in views] == [
        DatePrecision.DAY,
        DatePrecision.MONTH,
        DatePrecision.YEAR,
    ]


def test_la_pagina_siguiente_sigue_aunque_borren_la_foto_del_cursor(
    gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    photos = [
        _photo(gateway, album, ana, MARCH, NOW + timedelta(minutes=minute))
        for minute in range(3)
    ]
    [newest, middle] = gateway.list_of(album.id, BY_DATE, 2, None)
    cursor = PhotoCursor.after(middle, BY_DATE)
    gateway.delete(album.id, middle.photo.id)

    assert [
        view.photo.id for view in gateway.list_of(album.id, BY_DATE, 2, cursor)
    ] == [photos[0].id]
    assert newest.photo.id == photos[2].id


def test_no_borra_una_foto_si_el_album_no_es_el_suyo(
    session: Session, gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    other = _album(session, ana)
    photo = _photo(gateway, album, ana)

    gateway.delete(other.id, photo.id)

    assert gateway.find(album.id, photo.id) == photo


def test_la_lista_no_trae_fotos_de_otro_album(
    session: Session, gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    other = _album(session, ana)
    _photo(gateway, other, ana)

    assert gateway.list_of(album.id, BY_DATE, 30, None) == []


def test_borrar_la_foto_de_portada_deja_el_album_sin_portada(
    session: Session, gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    albums = SqlAlbumGateway(session)
    photo = _photo(gateway, album, ana)
    albums.set_cover(album.id, AlbumCover(photo_id=photo.id))
    access = albums.find_for_user(album.id, ana)
    assert access is not None
    assert access.album.cover == AlbumCover(photo_id=photo.id)

    gateway.delete(album.id, photo.id)

    assert gateway.find(album.id, photo.id) is None
    access = albums.find_for_user(album.id, ana, for_update=True)
    assert access is not None
    assert access.album.cover is None


def test_la_portada_subida_se_ve_en_la_lista_de_inicio(
    session: Session, album: Album, ana: uuid.UUID
) -> None:
    albums = SqlAlbumGateway(session)
    cover = AlbumCover(upload_key=f"albums/{album.id}/cover/x")
    albums.set_cover(album.id, cover)

    [item] = albums.list_for_user(ana, 10, None)

    assert item.album.cover == cover


def test_claves_del_album_y_claves_en_uso(
    session: Session, gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    photo = _photo(gateway, album, ana)
    cover_key = f"albums/{album.id}/cover/x"
    SqlAlbumGateway(session).set_cover(album.id, AlbumCover(upload_key=cover_key))
    orphan = f"albums/{album.id}/photos/huerfana"

    assert sorted(gateway.keys_of_album(album.id)) == sorted(photo.keys)
    assert gateway.known_keys([*photo.keys, cover_key, orphan]) == {
        *photo.keys,
        cover_key,
    }
    assert gateway.known_keys([]) == set()


# ─── Lugar y edición (A4b) ─────────────────────────────────────────────────

CUSCO = PhotoLocation.of("Machu Picchu, Cusco", -13.163141, -72.545872)


def test_guarda_y_lee_el_lugar_con_6_decimales(
    gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    photo = _photo(gateway, album, ana, location=CUSCO)

    found = gateway.find(album.id, photo.id)
    assert found is not None and found.location == CUSCO
    assert found.location.latitude == Decimal("-13.163141")
    listed = gateway.list_of(album.id, BY_DATE, 10, None)
    assert listed[0].photo.location == CUSCO


def test_update_cambia_fecha_y_lugar_y_la_vista_lo_trae(
    gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    photo = _photo(gateway, album, ana)
    gateway.find(album.id, photo.id)  # la sesión ya la tiene cargada
    edited = replace(
        photo, taken_on=PhotoDate(date(2020, 1, 9), DatePrecision.DAY), location=CUSCO
    )

    gateway.update(edited)

    view = gateway.view(album.id, photo.id)
    assert view is not None and view.photo == edited


def test_update_quita_el_lugar(
    gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    photo = _photo(gateway, album, ana, location=CUSCO)

    gateway.update(replace(photo, location=None))

    found = gateway.find(album.id, photo.id)
    assert found is not None and found.location is None


def test_update_no_toca_una_foto_de_otro_album(
    session: Session, gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    other = _album(session, ana)
    photo = _photo(gateway, album, ana)

    gateway.update(replace(photo, album_id=other.id, location=CUSCO))

    found = gateway.find(album.id, photo.id)
    assert found is not None and found.location is None


# ─── Orden (A4e) ───────────────────────────────────────────────────────────


def _pages(
    gateway: SqlPhotoGateway, album: Album, order: PhotoOrder
) -> list[uuid.UUID]:
    """Todas las fotos, de a una por página: prueba el orden y el cursor."""
    ids: list[uuid.UUID] = []
    cursor = None
    while views := gateway.list_of(album.id, order, 1, cursor):
        ids.append(views[0].photo.id)
        cursor = PhotoCursor.after(views[0], order)
        assert len(ids) <= 10, "el cursor no avanza"
    return ids


def test_los_cuatro_ordenes_con_cursor(
    gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    january = PhotoDate(date(2025, 1, 1), DatePrecision.MONTH)
    a = _photo(gateway, album, ana, MARCH, NOW).id
    b = _photo(gateway, album, ana, january, NOW + timedelta(minutes=1)).id
    c = _photo(gateway, album, ana, MARCH, NOW + timedelta(minutes=2)).id

    assert _pages(gateway, album, PhotoOrder.TAKEN_DESC) == [c, a, b]
    assert _pages(gateway, album, PhotoOrder.TAKEN_ASC) == [b, a, c]
    assert _pages(gateway, album, PhotoOrder.UPLOADED_DESC) == [c, b, a]
    assert _pages(gateway, album, PhotoOrder.CUSTOM) == [a, b, c]


def test_ordena_a_mano_y_lo_nuevo_va_al_final(
    session: Session, gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    other = _album(session, ana)
    alien = _photo(gateway, other, ana).id
    a, b, c = (_photo(gateway, album, ana).id for _ in range(3))
    assert sorted(gateway.ids_of_album(album.id)) == sorted([a, b, c])

    gateway.arrange(album.id, [c, a, b])
    gateway.delete(album.id, a)
    new = _photo(gateway, album, ana).id

    views = gateway.list_of(album.id, PhotoOrder.CUSTOM, 10, None)
    assert [(view.photo.id, view.position) for view in views] == [
        (c, 1),
        (b, 3),
        (new, 4),
    ]
    assert _pages(gateway, other, PhotoOrder.CUSTOM) == [alien]


def test_ordenar_no_mueve_fotos_de_otro_album(
    session: Session, gateway: SqlPhotoGateway, album: Album, ana: uuid.UUID
) -> None:
    other = _album(session, ana)
    aliens = [_photo(gateway, other, ana).id for _ in range(2)]

    gateway.arrange(album.id, aliens[::-1])

    assert _pages(gateway, other, PhotoOrder.CUSTOM) == aliens


def test_guarda_el_orden_del_album(
    session: Session, album: Album, ana: uuid.UUID
) -> None:
    albums = SqlAlbumGateway(session)
    assert album.photo_order is PhotoOrder.TAKEN_DESC

    albums.save(album.change_photo_order(PhotoOrder.CUSTOM))

    access = albums.find_for_user(album.id, ana, for_update=True)
    assert access is not None
    assert access.album.photo_order is PhotoOrder.CUSTOM


def test_dos_subidas_a_la_vez_no_toman_la_misma_posicion(
    migrated_db: str, database_url: str
) -> None:
    # Dos conexiones de verdad: la segunda espera el bloqueo de la primera.
    engine = create_engine(database_url)
    with Session(engine) as db:
        owner = _user(db, f"orden_{uuid.uuid4().hex[:8]}")
        album = _album(db, owner)
        db.commit()

    def upload(_: int) -> None:
        with Session(engine) as db:
            SqlAlbumGateway(db).find_for_user(album.id, owner, for_update=True)
            _photo(SqlPhotoGateway(db), album, owner)
            db.commit()

    try:
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(upload, range(8)))
        with Session(engine) as db:
            views = SqlPhotoGateway(db).list_of(album.id, PhotoOrder.CUSTOM, 30, None)
            assert [view.position for view in views] == list(range(1, 9))
    finally:
        with Session(engine) as db:
            db.execute(text("DELETE FROM app_user WHERE id = :id"), {"id": owner})
            db.commit()
        engine.dispose()
