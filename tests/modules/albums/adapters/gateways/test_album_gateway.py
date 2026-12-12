"""SqlAlbumGateway contra PostgreSQL real (A1, RN-21, RN-26, RNF-02)."""

import uuid
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.album_gateway import SqlAlbumGateway
from app.modules.albums.entities.album import (
    Album,
    AlbumDates,
    AlbumRole,
    BaseCategory,
    Category,
)
from app.modules.albums.entities.errors import AlbumNameTakenError

NOW = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)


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
def gateway(session: Session) -> SqlAlbumGateway:
    return SqlAlbumGateway(session)


def _user(session: Session, username: str) -> uuid.UUID:
    # Con SQL directo: la cuenta la crea auth, y albums no usa su gateway.
    user_id = uuid.uuid4()
    session.execute(
        text(
            "INSERT INTO app_user (id, username, email, password_hash, first_name,"
            " paternal_surname, birth_date, status, email_verified_at)"
            " VALUES (:id, :username, :email, 'hash', 'Ana', 'Ríos', '2000-05-17',"
            " 'active', now())"
        ),
        {"id": user_id, "username": username, "email": f"{username}@correo.com"},
    )
    return user_id


def _album(owner_id: uuid.UUID, name: str = "Cusco") -> Album:
    return Album.create(
        owner_id=owner_id,
        name=name,
        category=Category.of_base(BaseCategory.TRAVEL),
        description="Con la promo",
        dates=AlbumDates.of(date(2026, 7, 20), date(2026, 7, 27)),
        now=NOW,
    )


def test_guarda_y_lee_el_album_de_su_duena(
    session: Session, gateway: SqlAlbumGateway
) -> None:
    ana = _user(session, "ana")
    album = _album(ana)

    gateway.add(album)
    access = gateway.find_for_user(album.id, ana)

    assert access is not None
    assert access.role is AlbumRole.OWNER
    assert access.album == album


def test_categoria_personalizada_y_sin_fecha(
    session: Session, gateway: SqlAlbumGateway
) -> None:
    ana = _user(session, "ana")
    album = replace(
        _album(ana), category=Category.of_custom("Mascotas"), dates=AlbumDates()
    )

    gateway.add(album)
    access = gateway.find_for_user(album.id, ana, for_update=True)

    assert access is not None and access.album == album


def test_for_update_bloquea_el_album_hasta_confirmar(
    migrated_db: str, database_url: str
) -> None:
    """Dos pedidos sobre el mismo álbum van de a uno: el tope de etiquetas
    (RN-75) y quitar/poner cuentan sobre datos al día (HU-09)."""
    engine = create_engine(database_url)
    with Session(engine) as setup:
        ana = _user(setup, "bloqueo")
        album = _album(ana)
        SqlAlbumGateway(setup).add(album)
        setup.commit()
    try:
        with Session(engine) as first, Session(engine) as second:
            assert SqlAlbumGateway(first).find_for_user(album.id, ana, for_update=True)
            second.execute(text("SET LOCAL lock_timeout = '200ms'"))
            with pytest.raises(OperationalError, match="lock"):
                SqlAlbumGateway(second).find_for_user(album.id, ana, for_update=True)
    finally:
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM app_user WHERE id = :id"), {"id": ana})
        engine.dispose()


def test_otra_cuenta_no_lo_encuentra(
    session: Session, gateway: SqlAlbumGateway
) -> None:  # RNF-02, D60
    ana, luis = _user(session, "ana"), _user(session, "luis")
    album = _album(ana)
    gateway.add(album)

    assert gateway.find_for_user(album.id, luis) is None
    assert gateway.list_for_user(luis, 10, None) == []


def test_un_miembro_lo_ve_con_su_rol(
    session: Session, gateway: SqlAlbumGateway
) -> None:
    ana, luis = _user(session, "ana"), _user(session, "luis")
    album = _album(ana)
    gateway.add(album)
    session.execute(
        text(
            "INSERT INTO album_member (album_id, user_id, role)"
            " VALUES (:a, :u, 'viewer')"
        ),
        {"a": album.id, "u": luis},
    )

    access = gateway.find_for_user(album.id, luis, for_update=True)

    assert access is not None and access.role is AlbumRole.VIEWER
    assert [a.role for a in gateway.list_for_user(luis, 10, None)] == [AlbumRole.VIEWER]


def test_nombre_repetido_del_mismo_dueno(
    session: Session, gateway: SqlAlbumGateway
) -> None:  # RN-21
    ana, luis = _user(session, "ana"), _user(session, "luis")
    first = _album(ana, "Cusco")
    gateway.add(first)

    assert gateway.owner_has_name(ana, "cUSCO")
    assert not gateway.owner_has_name(ana, "cusco", except_id=first.id)
    assert not gateway.owner_has_name(luis, "Cusco")
    gateway.add(_album(luis, "Cusco"))
    # Si dos peticiones pasan el chequeo a la vez, el índice decide.
    with pytest.raises(AlbumNameTakenError):
        gateway.add(_album(ana, "CUSCO"))


def test_lista_por_paginas_del_mas_nuevo(
    session: Session, gateway: SqlAlbumGateway
) -> None:
    ana = _user(session, "ana")
    albums = [_album(ana, f"Álbum {n}") for n in range(3)]
    for album in albums:
        gateway.add(album)

    first = gateway.list_for_user(ana, 2, None)
    rest = gateway.list_for_user(ana, 2, first[-1].album.id)

    ids = [a.album.id for a in first + rest]
    assert ids == sorted((a.id for a in albums), reverse=True)


def test_lista_propios_y_compartidos_por_paginas_con_su_dueno(
    session: Session, gateway: SqlAlbumGateway
) -> None:
    # A3b: dos consultas con UNION ALL; cada álbum una vez, con su dueño.
    ana, luis, eva = (
        _user(session, "ana"),
        _user(session, "luis"),
        _user(session, "eva"),
    )
    own_old, shared, own_new = (
        _album(ana, "Mío 1"),
        _album(luis, "De Luis"),
        _album(ana, "Mío 2"),
    )
    foreign = _album(eva, "De Eva")  # Ana no es miembro: no sale
    for album in (own_old, shared, own_new, foreign):
        gateway.add(album)
    session.execute(
        text(
            "INSERT INTO album_member (album_id, user_id, role)"
            " VALUES (:a, :u, 'editor')"
        ),
        {"a": shared.id, "u": ana},
    )

    first = gateway.list_for_user(ana, 2, None)
    rest = gateway.list_for_user(ana, 2, first[-1].album.id)

    listed = [(i.album.id, i.role, i.owner.username) for i in first + rest]
    assert listed == [
        (own_new.id, AlbumRole.OWNER, "ana"),
        (shared.id, AlbumRole.EDITOR, "luis"),
        (own_old.id, AlbumRole.OWNER, "ana"),
    ]
    assert (first[0].owner.first_name, first[0].owner.paternal_surname) == (
        "Ana",
        "Ríos",
    )


def test_guardar_cambios_actualiza_updated_at(
    session: Session, gateway: SqlAlbumGateway
) -> None:
    ana = _user(session, "ana")
    album = _album(ana)
    gateway.add(album)

    saved = gateway.save(
        album.edit(
            name="Cusco 2026",
            category=Category.of_custom("Promo"),
            description=None,
            dates=AlbumDates(),
        )
    )

    assert saved.name == "Cusco 2026"
    assert saved.updated_at > album.updated_at
    access = gateway.find_for_user(album.id, ana)
    assert access is not None and access.album == saved


def test_guardar_exige_el_mismo_dueno(
    session: Session, gateway: SqlAlbumGateway
) -> None:
    ana, luis = _user(session, "ana"), _user(session, "luis")
    album = _album(ana)
    gateway.add(album)

    with pytest.raises(LookupError):
        gateway.save(replace(album, owner_id=luis, name="Mío"))


def test_renombrar_a_un_nombre_usado_lo_frena_el_indice(
    session: Session, gateway: SqlAlbumGateway
) -> None:
    ana = _user(session, "ana")
    gateway.add(_album(ana, "Lima"))
    album = _album(ana, "Cusco")
    gateway.add(album)

    with pytest.raises(AlbumNameTakenError):
        gateway.save(replace(album, name="lima"))


def test_borrar_quita_el_album_y_sus_miembros(
    session: Session, gateway: SqlAlbumGateway
) -> None:  # RN-26
    ana, luis = _user(session, "ana"), _user(session, "luis")
    album = _album(ana)
    gateway.add(album)
    session.execute(
        text(
            "INSERT INTO album_member (album_id, user_id, role)"
            " VALUES (:a, :u, 'editor')"
        ),
        {"a": album.id, "u": luis},
    )

    gateway.delete(album.id, luis)  # no es el dueño: no borra nada
    assert gateway.find_for_user(album.id, ana) is not None

    gateway.delete(album.id, ana)

    assert gateway.find_for_user(album.id, ana) is None
    members = session.scalar(
        text("SELECT count(*) FROM album_member WHERE album_id = :a"), {"a": album.id}
    )
    assert members == 0
