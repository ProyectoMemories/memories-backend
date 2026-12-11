"""SqlTagGateway y el trigger de D94 contra PostgreSQL real (A2, RN-72 a RN-74)."""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.album_gateway import SqlAlbumGateway
from app.modules.albums.adapters.gateways.tag_gateway import SqlTagGateway
from app.modules.albums.entities.album import Album, AlbumDates, BaseCategory, Category
from app.modules.albums.entities.errors import InvalidTagError
from app.modules.albums.entities.tag import AlbumTag, TagName

NOW = datetime(2026, 12, 11, 15, 0, tzinfo=UTC)
CUSCO = TagName.parse("cusco")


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
def tags(session: Session) -> SqlTagGateway:
    return SqlTagGateway(session)


def _user(session: Session) -> uuid.UUID:
    user_id = uuid.uuid4()
    session.execute(
        text(
            "INSERT INTO app_user (id, username, email, password_hash, first_name,"
            " paternal_surname, birth_date, status, email_verified_at)"
            " VALUES (:id, :username, :email, 'hash', 'Ana', 'Ríos', '2000-05-17',"
            " 'active', now())"
        ),
        {"id": user_id, "username": f"u{user_id.hex[:10]}", "email": f"{user_id}@c.pe"},
    )
    return user_id


def _album(session: Session, owner_id: uuid.UUID) -> uuid.UUID:
    album = Album.create(
        owner_id=owner_id,
        name=f"Álbum {uuid.uuid4().hex[:6]}",
        category=Category.of_base(BaseCategory.TRAVEL),
        description=None,
        dates=AlbumDates(),
        now=NOW,
    )
    SqlAlbumGateway(session).add(album)
    return album.id


def _tag_rows(session: Session, name: str) -> int:
    return (
        session.scalar(
            text("SELECT count(*) FROM tag WHERE name = :name"), {"name": name}
        )
        or 0
    )


def test_pone_etiquetas_en_orden_y_sin_repetir(
    session: Session, tags: SqlTagGateway
) -> None:
    owner = _user(session)
    album_id = _album(session, owner)

    tags.add(album_id, TagName.parse("promo"), owner)
    tags.add(album_id, CUSCO, owner)
    tags.add(album_id, CUSCO, owner)

    assert tags.tags_of(album_id) == [
        AlbumTag(CUSCO, owner),
        AlbumTag(TagName.parse("promo"), owner),
    ]


def test_repetir_no_cambia_quien_la_puso(session: Session, tags: SqlTagGateway) -> None:
    owner = _user(session)
    editor = _user(session)
    album_id = _album(session, owner)

    tags.add(album_id, CUSCO, owner)
    tags.add(album_id, CUSCO, editor)

    assert tags.tags_of(album_id) == [AlbumTag(CUSCO, owner)]


def test_dos_albumes_comparten_la_fila_de_la_etiqueta(
    session: Session, tags: SqlTagGateway
) -> None:
    ana, luis = _user(session), _user(session)
    album_ana, album_luis = _album(session, ana), _album(session, luis)

    tags.add(album_ana, CUSCO, ana)
    tags.add(album_luis, CUSCO, luis)
    assert _tag_rows(session, "cusco") == 1

    # RNF-02: quitarla de un álbum no la quita del otro.
    tags.remove(album_ana, CUSCO)
    assert tags.tags_of(album_ana) == []
    assert tags.tags_of(album_luis) == [AlbumTag(CUSCO, luis)]
    assert _tag_rows(session, "cusco") == 1

    # RN-74: quitada del último álbum, desaparece.
    tags.remove(album_luis, CUSCO)
    assert _tag_rows(session, "cusco") == 0


def test_con_added_by_solo_quita_si_la_puso_esa_cuenta(
    session: Session, tags: SqlTagGateway
) -> None:
    owner, editor = _user(session), _user(session)
    album_id = _album(session, owner)
    tags.add(album_id, CUSCO, owner)

    tags.remove(album_id, CUSCO, added_by=editor)
    assert tags.tags_of(album_id) == [AlbumTag(CUSCO, owner)]

    tags.remove(album_id, CUSCO, added_by=owner)
    assert tags.tags_of(album_id) == []


def test_quitar_una_que_no_esta_no_falla(session: Session, tags: SqlTagGateway) -> None:
    owner = _user(session)
    album_id = _album(session, owner)

    tags.remove(album_id, CUSCO)

    assert tags.tags_of(album_id) == []


def test_si_quien_la_puso_se_borra_queda_sin_autor(
    session: Session, tags: SqlTagGateway
) -> None:
    owner, editor = _user(session), _user(session)
    album_id = _album(session, owner)
    tags.add(album_id, CUSCO, editor)

    session.execute(text("DELETE FROM app_user WHERE id = :id"), {"id": editor})

    assert tags.tags_of(album_id) == [AlbumTag(CUSCO, None)]


def test_si_la_etiqueta_desaparece_al_ponerla_se_reintenta(
    session: Session, tags: SqlTagGateway, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Simula la carrera de §7.5: la primera vez el id ya no existe (otra
    # petición acaba de quitar la última), y la clave foránea falla.
    owner = _user(session)
    album_id = _album(session, owner)
    real_tag_id = tags._tag_id
    calls: list[TagName] = []

    def vanished_once(name: TagName) -> uuid.UUID:
        calls.append(name)
        return uuid.uuid4() if len(calls) == 1 else real_tag_id(name)

    monkeypatch.setattr(tags, "_tag_id", vanished_once)

    tags.add(album_id, CUSCO, owner)

    assert len(calls) == 2
    assert tags.tags_of(album_id) == [AlbumTag(CUSCO, owner)]


def test_si_la_base_no_acepta_el_nombre_da_invalid_tag(
    session: Session, tags: SqlTagGateway
) -> None:
    # Red de seguridad de §7.5: si lower() de Python y de PostgreSQL no
    # coincidieran, el CHECK de D94 lo rechaza y se traduce al error de negocio.
    owner = _user(session)
    album_id = _album(session, owner)

    with pytest.raises(InvalidTagError):
        tags.add(album_id, TagName("Cusco"), owner)  # sin parse: con mayúscula

    assert tags.tags_of(album_id) == []  # la sesión sigue usable
