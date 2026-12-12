"""SqlMemberGateway de A3b contra PostgreSQL real: ver, cambiar el rol y sacar.

Reglas: RN-27, RN-69, RN-70, RN-78, RNF-02; D96.
"""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.album_gateway import SqlAlbumGateway
from app.modules.albums.adapters.gateways.member_gateway import SqlMemberGateway
from app.modules.albums.entities.album import (
    Album,
    AlbumDates,
    AlbumRole,
    BaseCategory,
    Category,
)

NOW = datetime(2026, 12, 11, 15, 0, tzinfo=UTC)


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


def _user(session: Session, username: str, first_name: str, surname: str) -> uuid.UUID:
    # Con SQL directo: la cuenta la crea auth, y albums no usa su gateway.
    user_id = uuid.uuid4()
    session.execute(
        text(
            "INSERT INTO app_user (id, username, email, password_hash, first_name,"
            " paternal_surname, birth_date, status, email_verified_at)"
            " VALUES (:id, :username, :email, 'hash', :first_name, :surname,"
            " '2000-05-17', 'active', now())"
        ),
        {
            "id": user_id,
            "username": username,
            "email": f"{username}@x.pe",
            "first_name": first_name,
            "surname": surname,
        },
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


@pytest.fixture
def victor(session: Session) -> uuid.UUID:
    return _user(session, "victor", "Victor", "Vergara")


def test_lista_por_nombre_sin_el_dueno_ni_otros_albumes(
    session: Session, victor: uuid.UUID
) -> None:
    mine, other = _album(session, victor), _album(session, victor)
    zoe = _user(session, "zoe", "zoe", "Alva")
    ana_b = _user(session, "ana.b", "Ana", "Torres")
    ana_a = _user(session, "ana.a", "ana", "Ríos")
    luis = _user(session, "luis", "Luis", "Paz")
    members = SqlMemberGateway(session)
    members.add(mine.id, zoe, AlbumRole.EDITOR)
    members.add(mine.id, ana_b, AlbumRole.VIEWER)
    members.add(mine.id, ana_a, AlbumRole.EDITOR)
    members.add(other.id, luis, AlbumRole.EDITOR)

    listed = members.list_of(mine.id)

    assert [(m.username, m.role) for m in listed] == [
        ("ana.a", AlbumRole.EDITOR),
        ("ana.b", AlbumRole.VIEWER),
        ("zoe", AlbumRole.EDITOR),
    ]
    assert (listed[0].first_name, listed[0].paternal_surname) == ("ana", "Ríos")


def test_get_trae_al_miembro_y_none_al_dueno_o_a_otro(
    session: Session, victor: uuid.UUID
) -> None:
    album = _album(session, victor)
    ana = _user(session, "ana", "Ana", "Ríos")
    members = SqlMemberGateway(session)
    members.add(album.id, ana, AlbumRole.VIEWER)

    member = members.get(album.id, ana)

    assert member is not None and member.role is AlbumRole.VIEWER
    assert members.get(album.id, victor) is None
    assert members.get(_album(session, victor).id, ana) is None


def test_cambiar_el_rol_solo_toca_ese_album(
    session: Session, victor: uuid.UUID
) -> None:
    mine, other = _album(session, victor), _album(session, victor)
    ana = _user(session, "ana", "Ana", "Ríos")
    members = SqlMemberGateway(session)
    members.add(mine.id, ana, AlbumRole.EDITOR)
    members.add(other.id, ana, AlbumRole.EDITOR)

    members.set_role(mine.id, ana, AlbumRole.VIEWER)

    access = SqlAlbumGateway(session).find_for_user(mine.id, ana)
    assert access is not None and access.role is AlbumRole.VIEWER
    still = members.get(other.id, ana)
    assert still is not None and still.role is AlbumRole.EDITOR


def test_sacar_quita_el_acceso_y_repetirlo_no_falla(
    session: Session, victor: uuid.UUID
) -> None:
    album = _album(session, victor)
    ana = _user(session, "ana", "Ana", "Ríos")
    members = SqlMemberGateway(session)
    members.add(album.id, ana, AlbumRole.EDITOR)

    members.remove(album.id, ana)
    members.remove(album.id, ana)

    # RN-27: su próxima petición ya no encuentra el álbum.
    assert SqlAlbumGateway(session).find_for_user(album.id, ana) is None
    assert SqlAlbumGateway(session).find_for_user(album.id, victor) is not None
    assert members.list_of(album.id) == []
