"""Gateways de A3 contra PostgreSQL real: invitaciones, miembros y cuentas.

Reglas: RN-28, RN-77, RN-80, RNF-02; D96.
"""

import time
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.album_gateway import SqlAlbumGateway
from app.modules.albums.adapters.gateways.invitation_gateway import (
    SqlInvitationGateway,
)
from app.modules.albums.adapters.gateways.member_gateway import (
    SqlMemberGateway,
    SqlPeopleDirectory,
)
from app.modules.albums.adapters.services.secret_invitation_tokens import (
    SecretInvitationTokens,
)
from app.modules.albums.entities.album import (
    Album,
    AlbumDates,
    AlbumRole,
    BaseCategory,
    Category,
)
from app.modules.albums.entities.invitation import Invitation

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


def _user(session: Session, username: str, email: str | None = None) -> uuid.UUID:
    # Con SQL directo: la cuenta la crea auth, y albums no usa su gateway.
    user_id = uuid.uuid4()
    session.execute(
        text(
            "INSERT INTO app_user (id, username, email, password_hash, first_name,"
            " paternal_surname, birth_date, status, email_verified_at)"
            " VALUES (:id, :username, :email, 'hash', 'Ana', 'Ríos', '2000-05-17',"
            " 'active', now())"
        ),
        {"id": user_id, "username": username, "email": email or f"{username}@x.pe"},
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


def _invite(
    session: Session, album: Album, email: str, at: datetime = NOW
) -> tuple[Invitation, str]:
    token, token_hash = SecretInvitationTokens().new()
    invitation = Invitation.create(
        album.id, email, AlbumRole.EDITOR, album.owner_id, at
    )
    SqlInvitationGateway(session).add(invitation, token_hash)
    return invitation, token


def test_guarda_y_encuentra_por_el_hash_del_token(session: Session) -> None:
    victor = _user(session, "victor")
    album = _album(session, victor)
    invitation, token = _invite(session, album, "Ana@X.pe")

    found = SqlInvitationGateway(session).find_by_token_hash(
        SecretInvitationTokens().hash(token)
    )

    assert found is not None
    assert found.invitation == invitation
    assert found.invitation.email == "ana@x.pe"
    assert (found.album_name, found.album_owner_id) == (album.name, victor)
    stored = session.scalar(text("SELECT token_hash FROM album_invitation"))
    assert stored != token  # nunca el token en claro


def test_el_hash_del_token_es_unico(session: Session) -> None:
    album = _album(session, _user(session, "victor"))
    one = Invitation.create(album.id, "a@x.pe", AlbumRole.EDITOR, album.owner_id, NOW)
    two = Invitation.create(album.id, "b@x.pe", AlbumRole.EDITOR, album.owner_id, NOW)
    gateway = SqlInvitationGateway(session)
    gateway.add(one, "mismo-hash")
    with pytest.raises(IntegrityError, match="uq_album_invitation_token"):
        gateway.add(two, "mismo-hash")


def test_pendientes_sin_usadas_anuladas_ni_vencidas(session: Session) -> None:
    album = _album(session, _user(session, "victor"))
    gateway = SqlInvitationGateway(session)
    old, _ = _invite(session, album, "vieja@x.pe", NOW - timedelta(hours=25))
    used, _ = _invite(session, album, "usada@x.pe")
    gone, _ = _invite(session, album, "anulada@x.pe")
    first, _ = _invite(session, album, "primera@x.pe")
    last, _ = _invite(session, album, "ultima@x.pe")
    gateway.mark_used(used.accept(_user(session, "usada", "usada@x.pe"), NOW))
    gateway.revoke(gone.id, NOW)

    pending = gateway.pending_of(album.id, NOW)

    assert [i.email for i in pending] == ["ultima@x.pe", "primera@x.pe"]
    stored = gateway.get(album.id, used.id)
    assert stored is not None and stored.used_at == NOW


def test_invitar_otra_vez_anula_solo_la_pendiente_de_ese_correo(
    session: Session,
) -> None:
    # RN-77.
    album = _album(session, _user(session, "victor"))
    gateway = SqlInvitationGateway(session)
    ana, _ = _invite(session, album, "ana@x.pe")
    luis, _ = _invite(session, album, "luis@x.pe")

    gateway.revoke_pending_to(album.id, "ana@x.pe", NOW)

    assert [i.id for i in gateway.pending_of(album.id, NOW)] == [luis.id]
    revoked = gateway.get(album.id, ana.id)
    assert revoked is not None and revoked.revoked_at == NOW


def test_get_no_trae_una_invitacion_de_otro_album(session: Session) -> None:
    victor = _user(session, "victor")
    mine = _album(session, victor)
    other = _album(session, _user(session, "otro"))
    invitation, _ = _invite(session, other, "ana@x.pe")
    assert SqlInvitationGateway(session).get(mine.id, invitation.id) is None


def test_miembros_cuenta_correo_y_agregar_sin_pisar_el_rol(session: Session) -> None:
    album = _album(session, _user(session, "victor"))
    ana = _user(session, "ana", "Ana@X.pe")
    members = SqlMemberGateway(session)

    assert members.count(album.id) == 0
    members.add(album.id, ana, AlbumRole.VIEWER)
    members.add(album.id, ana, AlbumRole.EDITOR)  # ya era miembro: no cambia

    assert members.count(album.id) == 1
    assert members.has_email(album.id, "ana@x.pe")
    assert not members.has_email(album.id, "luis@x.pe")
    access = SqlAlbumGateway(session).find_for_user(album.id, ana)
    assert access is not None and access.role is AlbumRole.VIEWER


def test_has_email_no_mira_otros_albumes(session: Session) -> None:
    # RNF-02: ser miembro de otro álbum no cuenta.
    victor = _user(session, "victor")
    mine, other = _album(session, victor), _album(session, victor)
    ana = _user(session, "ana")
    SqlMemberGateway(session).add(other.id, ana, AlbumRole.EDITOR)
    assert not SqlMemberGateway(session).has_email(mine.id, "ana@x.pe")


def test_people_lee_la_cuenta_y_none_si_no_existe(session: Session) -> None:
    ana = _user(session, "ana")
    person = SqlPeopleDirectory(session).get(ana)
    assert person is not None
    assert (person.first_name, person.paternal_surname) == ("Ana", "Ríos")
    assert (person.username, person.email) == ("ana", "ana@x.pe")
    assert SqlPeopleDirectory(session).get(uuid.uuid4()) is None


def test_aceptar_bloquea_la_invitacion_hasta_confirmar(
    migrated_db: str, database_url: str
) -> None:
    """Dos aceptaciones a la vez van de a una: la segunda ya la ve usada."""
    engine = create_engine(database_url)
    with Session(engine) as setup:
        victor = _user(setup, "bloqueo_inv")
        album = _album(setup, victor)
        _, token = _invite(setup, album, "ana@x.pe")
        setup.commit()
    token_hash = SecretInvitationTokens().hash(token)
    try:
        with Session(engine) as first, Session(engine) as second:
            assert SqlInvitationGateway(first).find_by_token_hash(
                token_hash, for_update=True
            )
            second.execute(text("SET LOCAL lock_timeout = '200ms'"))
            with pytest.raises(OperationalError, match="lock"):
                SqlInvitationGateway(second).find_by_token_hash(
                    token_hash, for_update=True
                )
    finally:
        with engine.begin() as connection:
            connection.execute(
                text("DELETE FROM app_user WHERE id = :id"), {"id": victor}
            )
        engine.dispose()


def test_reinvitar_mientras_se_acepta_no_anula_la_usada(
    migrated_db: str, database_url: str
) -> None:
    """Carrera del reviewer: A acepta (bloquea la invitación) y B, el dueño,
    reinvita al mismo correo. Cuando A confirma, B no falla ni anula la usada."""
    engine = create_engine(database_url)
    with Session(engine) as setup:
        victor = _user(setup, "carrera_inv")
        ana = _user(setup, "carrera_ana", "ana@x.pe")
        album = _album(setup, victor)
        invitation, token = _invite(setup, album, "ana@x.pe")
        setup.commit()
    token_hash = SecretInvitationTokens().hash(token)
    try:
        with Session(engine) as accepting, Session(engine) as reinviting:
            gateway = SqlInvitationGateway(accepting)
            found = gateway.find_by_token_hash(token_hash, for_update=True)
            assert found is not None
            gateway.mark_used(found.invitation.accept(ana, NOW))
            # B espera el bloqueo de A en otro hilo; A confirma enseguida.
            with ThreadPoolExecutor(max_workers=1) as pool:
                waiting = pool.submit(
                    SqlInvitationGateway(reinviting).revoke_pending_to,
                    album.id,
                    "ana@x.pe",
                    NOW,
                )
                time.sleep(0.3)
                accepting.commit()
                waiting.result(timeout=5)
            reinviting.commit()
        with Session(engine) as check:
            stored = SqlInvitationGateway(check).get(album.id, invitation.id)
            assert stored is not None
            assert (stored.used_by, stored.revoked_at) == (ana, None)
    finally:
        with engine.begin() as connection:
            connection.execute(
                text("DELETE FROM app_user WHERE id IN (:a, :b)"),
                {"a": victor, "b": ana},
            )
        engine.dispose()
