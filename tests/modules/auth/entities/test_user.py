from datetime import UTC, date, datetime, timedelta

import pytest

from app.modules.auth.entities.errors import (
    AccountNotActiveError,
    AccountPendingDeletionError,
    AccountSuspendedError,
    CannotSuspendSuperuserError,
    DeletionPeriodOverError,
    EmailNotVerifiedError,
)
from app.modules.auth.entities.user import AccountStatus, User

NOW = datetime(2026, 11, 19, 12, 0, tzinfo=UTC)


def _user(status: AccountStatus = AccountStatus.ACTIVE, **changes: object) -> User:
    user = User.register(
        username="ana.rios",
        email="ana@correo.com",
        password_hash="hash",
        first_name="Ana",
        paternal_surname="Ríos",
        maternal_surname=None,
        birth_date=date(2000, 5, 17),
    )
    user.status = status
    for field, value in changes.items():
        setattr(user, field, value)
    return user


def test_una_cuenta_nueva_empieza_sin_verificar() -> None:
    user = _user(AccountStatus.UNVERIFIED)
    fresh = User.register(
        username=user.username,
        email=user.email,
        password_hash="hash",
        first_name="Ana",
        paternal_surname="Ríos",
        maternal_surname=None,
        birth_date=user.birth_date,
    )

    assert fresh.status is AccountStatus.UNVERIFIED
    assert fresh.id.version == 7
    assert fresh.id != user.id


def test_verificar_activa_la_cuenta_una_sola_vez() -> None:
    user = _user(AccountStatus.UNVERIFIED)

    assert user.verify_email(NOW) is True
    assert (user.status, user.email_verified_at) == (AccountStatus.ACTIVE, NOW)
    assert user.verify_email(NOW + timedelta(hours=1)) is False
    assert user.email_verified_at == NOW


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (AccountStatus.UNVERIFIED, EmailNotVerifiedError),
        (AccountStatus.SUSPENDED, AccountSuspendedError),
    ],
)
def test_estados_que_no_pueden_entrar(status: AccountStatus, error: type) -> None:
    with pytest.raises(error):
        _user(status).admit_login(NOW)


def test_entrar_reactiva_una_cuenta_desactivada() -> None:
    user = _user(AccountStatus.DEACTIVATED)

    user.admit_login(NOW)

    assert user.is_active


def test_desactivar_una_cuenta_activa() -> None:  # U3, RN-68
    user = _user()

    user.deactivate()

    assert user.status is AccountStatus.DEACTIVATED
    assert not user.is_active


@pytest.mark.parametrize(
    "status",
    [
        AccountStatus.UNVERIFIED,
        AccountStatus.DEACTIVATED,
        AccountStatus.PENDING_DELETION,
        AccountStatus.SUSPENDED,
    ],
)
def test_solo_se_desactiva_una_cuenta_activa(status: AccountStatus) -> None:
    user = _user(status)

    with pytest.raises(AccountNotActiveError):
        user.deactivate()

    assert user.status is status


def test_pedir_la_eliminacion_guarda_el_estado_y_la_fecha() -> None:  # RN-14
    user = _user()

    user.request_deletion(NOW)

    assert user.status is AccountStatus.PENDING_DELETION
    assert user.deletion_requested_at == NOW
    assert not user.is_active


@pytest.mark.parametrize(
    "status",
    [
        AccountStatus.UNVERIFIED,
        AccountStatus.DEACTIVATED,
        AccountStatus.PENDING_DELETION,
        AccountStatus.SUSPENDED,
    ],
)
def test_solo_se_pide_eliminar_una_cuenta_activa(status: AccountStatus) -> None:
    user = _user(status)

    with pytest.raises(AccountNotActiveError):
        user.request_deletion(NOW)

    assert user.status is status


def test_entrar_dentro_de_30_dias_cancela_la_eliminacion() -> None:
    user = _user(
        AccountStatus.PENDING_DELETION, deletion_requested_at=NOW - timedelta(days=29)
    )

    user.admit_login(NOW)

    assert (user.status, user.deletion_requested_at) == (AccountStatus.ACTIVE, None)


def test_pasados_30_dias_ya_no_se_puede_cancelar() -> None:
    user = _user(
        AccountStatus.PENDING_DELETION, deletion_requested_at=NOW - timedelta(days=30)
    )

    with pytest.raises(DeletionPeriodOverError):
        user.admit_login(NOW)
    assert user.status is AccountStatus.PENDING_DELETION


def test_cambiar_la_contrasena_mueve_la_fecha() -> None:
    user = _user()

    user.change_password("hash-nuevo", NOW)

    assert (user.password_hash, user.password_changed_at) == ("hash-nuevo", NOW)


def test_rehacer_el_hash_no_cuenta_como_cambio() -> None:
    user = _user()

    user.replace_password_hash("hash-al-dia")

    assert user.password_hash == "hash-al-dia"
    assert user.password_changed_at is None


@pytest.mark.parametrize(
    ("status", "can_recover"),
    [
        (AccountStatus.ACTIVE, True),
        (AccountStatus.UNVERIFIED, True),
        (AccountStatus.DEACTIVATED, True),
        (AccountStatus.PENDING_DELETION, True),
        (AccountStatus.SUSPENDED, False),
    ],
)
def test_quien_puede_recuperar_la_contrasena(
    status: AccountStatus, can_recover: bool
) -> None:
    assert _user(status).can_recover_password is can_recover


def test_una_cuenta_registrada_nunca_es_superusuario() -> None:  # D28
    assert _user().is_superuser is False


def test_el_superusuario_del_archivo_entra_activo_y_verificado() -> None:  # D90
    user = User.create_superuser(
        username="vic.admin",
        email="vic@correo.com",
        password_hash="hash",
        first_name="Victor",
        paternal_surname="Vergara",
        maternal_surname=None,
        birth_date=date(2000, 1, 31),
        now=NOW,
    )

    assert user.is_superuser is True
    assert user.status is AccountStatus.ACTIVE
    assert user.email_verified_at == NOW


def test_dar_y_quitar_el_rol_de_superusuario() -> None:  # D90
    user = _user()

    assert user.promote_to_superuser() is True
    assert user.promote_to_superuser() is False
    user.demote_superuser()
    assert user.is_superuser is False


@pytest.mark.parametrize(
    "status",
    [AccountStatus.UNVERIFIED, AccountStatus.ACTIVE, AccountStatus.DEACTIVATED],
)
def test_suspender_una_cuenta_normal(status: AccountStatus) -> None:  # RN-16
    user = _user(status)

    assert user.suspend(NOW) is True
    assert user.status is AccountStatus.SUSPENDED
    assert user.suspended_at == NOW
    assert user.suspend(NOW) is False  # ya estaba


def test_no_se_suspende_a_un_superusuario_ni_a_una_pendiente_de_eliminacion() -> None:
    admin = _user(is_superuser=True)
    pending = _user(AccountStatus.PENDING_DELETION, deletion_requested_at=NOW)

    with pytest.raises(CannotSuspendSuperuserError):
        admin.suspend(NOW)
    with pytest.raises(AccountPendingDeletionError):
        pending.suspend(NOW)


def test_levantar_la_suspension_vuelve_a_activa_o_sin_verificar() -> None:
    verified = _user(email_verified_at=NOW)
    never_verified = _user(AccountStatus.UNVERIFIED)
    verified.suspend(NOW)
    never_verified.suspend(NOW)

    assert verified.lift_suspension() is True
    assert never_verified.lift_suspension() is True

    assert verified.status is AccountStatus.ACTIVE
    assert never_verified.status is AccountStatus.UNVERIFIED
    assert verified.suspended_at is None
    assert verified.lift_suspension() is False  # ya no estaba suspendida
