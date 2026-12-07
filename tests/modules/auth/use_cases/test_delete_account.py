import uuid
from datetime import timedelta

import pytest

from app.modules.auth.entities.user import AccountStatus
from app.modules.auth.entities.user_session import ClientPlatform
from app.modules.auth.use_cases.delete_account import DeleteAccountInput
from app.modules.auth.use_cases.errors import (
    CurrentPasswordIncorrectError,
    InvalidCredentialsError,
    NotAuthenticatedError,
)
from app.modules.auth.use_cases.log_in import LogInInput
from tests.modules.auth.use_cases.conftest import PASSWORD, AuthKit


def _open_two_sessions(kit: AuthKit) -> None:
    for platform in (ClientPlatform.ANDROID, ClientPlatform.WEB):
        kit.log_in().execute(LogInInput("ana.rios", PASSWORD, platform, None))


def _revoked(kit: AuthKit) -> list[bool]:
    return [s.revoked_at is not None for s in kit.sessions.sessions.values()]


def _log_in(kit: AuthKit) -> None:
    kit.log_in().execute(LogInInput("ana.rios", PASSWORD, ClientPlatform.WEB, None))


def test_queda_pendiente_y_cierra_todas_las_sesiones(kit: AuthKit) -> None:
    user = kit.add_user()
    _open_two_sessions(kit)

    kit.delete_account().execute(DeleteAccountInput(user.id, PASSWORD))

    saved = kit.users.get(user.id)
    assert saved is not None
    assert saved.status is AccountStatus.PENDING_DELETION
    assert saved.deletion_requested_at == kit.clock()
    assert _revoked(kit) == [True, True]


def test_contrasena_incorrecta_no_cambia_nada(kit: AuthKit) -> None:
    user = kit.add_user()
    _open_two_sessions(kit)
    commits_before = kit.unit_of_work.commits

    with pytest.raises(CurrentPasswordIncorrectError):
        kit.delete_account().execute(DeleteAccountInput(user.id, "otra"))

    saved = kit.users.get(user.id)
    assert saved is not None
    assert saved.status is AccountStatus.ACTIVE
    assert _revoked(kit) == [False, False]
    assert kit.unit_of_work.commits == commits_before


def test_cuenta_que_ya_no_existe(kit: AuthKit) -> None:
    with pytest.raises(NotAuthenticatedError):
        kit.delete_account().execute(DeleteAccountInput(uuid.uuid4(), PASSWORD))


def test_doble_toque_la_segunda_es_sesion_cerrada(kit: AuthKit) -> None:
    user = kit.add_user()
    kit.delete_account().execute(DeleteAccountInput(user.id, PASSWORD))

    with pytest.raises(NotAuthenticatedError):
        kit.delete_account().execute(DeleteAccountInput(user.id, PASSWORD))


def test_iniciar_sesion_antes_de_30_dias_la_cancela(kit: AuthKit) -> None:  # RN-14
    user = kit.add_user()
    kit.delete_account().execute(DeleteAccountInput(user.id, PASSWORD))
    kit.clock.advance(timedelta(days=29))

    _log_in(kit)

    saved = kit.users.get(user.id)
    assert saved is not None
    assert saved.status is AccountStatus.ACTIVE
    assert saved.deletion_requested_at is None


def test_pasados_30_dias_no_deja_entrar(kit: AuthKit) -> None:  # RN-14
    user = kit.add_user()
    kit.delete_account().execute(DeleteAccountInput(user.id, PASSWORD))
    kit.clock.advance(timedelta(days=30))

    # Como una cuenta que no existe.
    with pytest.raises(InvalidCredentialsError):
        _log_in(kit)
