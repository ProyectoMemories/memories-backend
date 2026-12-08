"""SqlUserGateway contra PostgreSQL real."""

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.modules.auth.adapters.gateways.user_gateway import SqlUserGateway
from app.modules.auth.entities.errors import EmailTakenError, UsernameTakenError
from app.modules.auth.entities.privacy_consent import PrivacyConsent
from app.modules.auth.entities.user import AccountStatus, User
from app.modules.auth.use_cases.ports import AccountFilter

NOW = datetime(2026, 11, 19, 12, 0, tzinfo=UTC)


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


def _user(username: str = "ana.rios", email: str = "ana@correo.com") -> User:
    return User.register(
        username=username,
        email=email,
        password_hash="hash",
        first_name="Ana",
        paternal_surname="Ríos",
        maternal_surname=None,
        birth_date=date(2000, 5, 17),
    )


def _add(gateway: SqlUserGateway, user: User) -> None:
    consent = PrivacyConsent.accept(user_id=user.id, policy_version="v1", now=NOW)
    gateway.add(user, consent)


def test_guarda_y_lee_la_entidad_completa(session: Session) -> None:
    gateway = SqlUserGateway(session)
    user = _user()
    _add(gateway, user)

    saved = gateway.get(user.id)
    assert saved is not None
    # password_changed_at lo pone la base al crear la cuenta (DEFAULT now()).
    assert saved.password_changed_at is not None
    user.password_changed_at = saved.password_changed_at
    assert saved.created_at is not None  # también la pone la base
    user.created_at = saved.created_at
    assert saved == user
    assert gateway.get_by_email("ANA@correo.com") == user
    assert gateway.get_by_login("Ana.Rios") == user
    assert gateway.get_by_login("ana@CORREO.com") == user


def test_save_guarda_solo_lo_que_cambia_el_negocio(session: Session) -> None:
    gateway = SqlUserGateway(session)
    user = _user()
    _add(gateway, user)

    user.verify_email(NOW)
    gateway.save(user)
    session.flush()
    session.expire_all()

    saved = gateway.get(user.id)
    assert saved is not None
    assert (saved.status, saved.email_verified_at) == (AccountStatus.ACTIVE, NOW)


def test_save_guarda_el_cambio_de_contrasena_al_microsegundo(session: Session) -> None:
    """El enlace de un solo uso compara esta fecha exacta (RN-19)."""
    gateway = SqlUserGateway(session)
    user = _user()
    _add(gateway, user)
    lima = timezone(timedelta(hours=-5))
    changed_at = datetime(2026, 11, 19, 7, 0, 0, 123456, tzinfo=lima)

    user.change_password("hash-nuevo", changed_at)
    gateway.save(user)
    session.flush()
    session.expire_all()

    saved = gateway.get_for_update(user.id)
    assert saved is not None
    assert (saved.password_hash, saved.password_changed_at) == (
        "hash-nuevo",
        changed_at,
    )


@pytest.mark.parametrize(
    ("username", "email", "error"),
    [
        ("ANA.RIOS", "otra@correo.com", UsernameTakenError),
        ("otra.persona", "Ana@Correo.com", EmailTakenError),
    ],
)
def test_valores_repetidos_dan_el_error_de_negocio(
    session: Session, username: str, email: str, error: type
) -> None:
    gateway = SqlUserGateway(session)
    _add(gateway, _user())

    with pytest.raises(error):
        _add(gateway, _user(username, email))


def test_save_con_usuario_de_otra_cuenta_da_username_taken(session: Session) -> None:
    gateway = SqlUserGateway(session)
    ana, luis = _user(), _user("luis.paz", "luis@correo.com")
    _add(gateway, ana)
    _add(gateway, luis)

    luis.change_username("ANA.RIOS")  # sin importar mayúsculas (RN-09)

    with pytest.raises(UsernameTakenError):
        gateway.save(luis)


def test_save_cambia_las_mayusculas_del_propio_usuario(session: Session) -> None:
    gateway = SqlUserGateway(session)
    ana = _user()
    _add(gateway, ana)

    ana.change_username("Ana.Rios")
    gateway.save(ana)

    saved = gateway.get(ana.id)
    assert saved is not None
    assert saved.username == "Ana.Rios"


def _pending(user: User, requested_at: datetime) -> User:
    user.verify_email(NOW)
    user.request_deletion(requested_at)
    return user


def test_purga_solo_las_vencidas_y_borra_lo_suyo(session: Session) -> None:
    """RN-14: las pedidas hasta el corte se borran con su consentimiento."""
    gateway = SqlUserGateway(session)
    cutoff = NOW
    ana = _user()
    luis = _user("luis.paz", "luis@correo.com")
    carla = _user("carla.sol", "carla@correo.com")
    for user in (ana, luis, carla):
        _add(gateway, user)
    # Justo en el corte también se borra: el <= es el mismo límite de admit_login.
    gateway.save(_pending(ana, cutoff))
    gateway.save(_pending(luis, cutoff + timedelta(seconds=1)))
    carla.verify_email(NOW)
    gateway.save(carla)
    session.flush()

    assert gateway.delete_pending_deletion_before(cutoff) == 1

    session.expire_all()
    assert gateway.get(ana.id) is None
    assert gateway.get(luis.id) is not None
    assert gateway.get(carla.id) is not None
    consents = session.execute(
        text("SELECT count(*) FROM privacy_consent WHERE user_id = :id"),
        {"id": ana.id},
    ).scalar_one()
    assert consents == 0


def test_tras_la_purga_su_usuario_y_su_correo_quedan_libres(session: Session) -> None:
    gateway = SqlUserGateway(session)
    ana = _user()
    _add(gateway, ana)
    gateway.save(_pending(ana, NOW - timedelta(days=31)))
    session.flush()
    gateway.delete_pending_deletion_before(NOW - timedelta(days=30))

    _add(gateway, _user())

    assert gateway.get_by_login("ana.rios") is not None


def test_guarda_el_rol_de_superusuario_y_los_lista(session: Session) -> None:  # D90
    gateway = SqlUserGateway(session)
    admin = User.create_superuser(
        username="vic.admin",
        email="vic@correo.com",
        password_hash="hash",
        first_name="Victor",
        paternal_surname="Vergara",
        maternal_surname=None,
        birth_date=date(2000, 1, 31),
        now=NOW,
    )
    _add(gateway, admin)
    ana = _user()
    _add(gateway, ana)

    assert [u.username for u in gateway.list_superusers()] == ["vic.admin"]

    ana.promote_to_superuser()
    gateway.save(ana)
    admin.demote_superuser()
    gateway.save(admin)

    assert [u.username for u in gateway.list_superusers()] == ["ana.rios"]
    saved_admin = gateway.get(admin.id)
    assert saved_admin is not None
    assert saved_admin.is_superuser is False


def test_lista_las_cuentas_por_paginas_y_busca_por_prefijo(session: Session) -> None:
    gateway = SqlUserGateway(session)
    for name in ("ana.rios", "ana_paz", "luis.paz"):
        _add(gateway, _user(name, f"{name}@correo.com"))

    first = gateway.list_accounts(AccountFilter(), 2, None)
    rest = gateway.list_accounts(AccountFilter(), 2, first[-1].id)

    # De la más nueva a la más antigua, sin repetir.
    assert [u.username for u in first + rest] == ["luis.paz", "ana_paz", "ana.rios"]
    assert [
        u.username for u in gateway.list_accounts(AccountFilter(search="ANA"), 10, None)
    ] == [
        "ana_paz",
        "ana.rios",
    ]
    # "_" se busca tal cual, no como comodín.
    assert [
        u.username
        for u in gateway.list_accounts(AccountFilter(search="ana_"), 10, None)
    ] == ["ana_paz"]
    assert [
        u.username
        for u in gateway.list_accounts(AccountFilter(search="luis.paz@"), 10, None)
    ] == ["luis.paz"]
    assert gateway.list_accounts(AccountFilter(search="%"), 10, None) == []
    # Sin escaparla, una "\\" al final haría fallar el LIKE en PostgreSQL.
    assert gateway.list_accounts(AccountFilter(search="ana\\"), 10, None) == []


def test_filtra_por_estado_y_superusuario(session: Session) -> None:
    gateway = SqlUserGateway(session)
    for name in ("ana.rios", "luis.paz", "vic.admin"):
        _add(gateway, _user(name, f"{name}@correo.com"))
    luis = gateway.get_by_login("luis.paz")
    vic = gateway.get_by_login("vic.admin")
    assert luis is not None and vic is not None
    luis.suspend(datetime.now(UTC))
    vic.is_superuser = True
    gateway.save(luis)
    gateway.save(vic)

    def names(filters: AccountFilter) -> list[str]:
        return [u.username for u in gateway.list_accounts(filters, 10, None)]

    assert names(AccountFilter(status=AccountStatus.SUSPENDED)) == ["luis.paz"]
    assert names(AccountFilter(is_superuser=True)) == ["vic.admin"]
    assert names(AccountFilter(is_superuser=False)) == ["luis.paz", "ana.rios"]
    assert names(AccountFilter(search="a", status=AccountStatus.UNVERIFIED)) == [
        "ana.rios"
    ]


def test_guarda_la_suspension(session: Session) -> None:
    gateway = SqlUserGateway(session)
    user = _user()
    user.status = AccountStatus.ACTIVE
    user.email_verified_at = NOW
    _add(gateway, user)

    user.suspend(NOW)
    gateway.save(user)
    saved = gateway.get(user.id)
    assert saved is not None and saved.suspended_at == NOW

    user.lift_suspension()
    gateway.save(user)
    saved = gateway.get(user.id)
    assert saved is not None
    assert (saved.status, saved.suspended_at) == (AccountStatus.ACTIVE, None)
