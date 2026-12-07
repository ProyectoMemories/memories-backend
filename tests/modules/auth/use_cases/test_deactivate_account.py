import uuid

import pytest

from app.modules.auth.entities.user import AccountStatus
from app.modules.auth.entities.user_session import ClientPlatform
from app.modules.auth.use_cases.deactivate_account import DeactivateAccountInput
from app.modules.auth.use_cases.errors import (
    CurrentPasswordIncorrectError,
    NotAuthenticatedError,
)
from app.modules.auth.use_cases.log_in import LogInInput
from tests.modules.auth.use_cases.conftest import PASSWORD, AuthKit


def _open_two_sessions(kit: AuthKit) -> None:
    for platform in (ClientPlatform.ANDROID, ClientPlatform.WEB):
        kit.log_in().execute(LogInInput("ana.rios", PASSWORD, platform, None))


def _revoked(kit: AuthKit) -> list[bool]:
    return [s.revoked_at is not None for s in kit.sessions.sessions.values()]


def test_desactiva_y_cierra_todas_las_sesiones(kit: AuthKit) -> None:
    user = kit.add_user()
    _open_two_sessions(kit)
    commits_before = kit.unit_of_work.commits

    kit.deactivate_account().execute(DeactivateAccountInput(user.id, PASSWORD))

    saved = kit.users.get(user.id)
    assert saved is not None
    assert saved.status is AccountStatus.DEACTIVATED
    assert _revoked(kit) == [True, True]
    assert kit.unit_of_work.commits == commits_before + 1


def test_contrasena_incorrecta_no_cambia_nada(kit: AuthKit) -> None:
    user = kit.add_user()
    _open_two_sessions(kit)
    commits_before = kit.unit_of_work.commits

    with pytest.raises(CurrentPasswordIncorrectError):
        kit.deactivate_account().execute(DeactivateAccountInput(user.id, "otra"))

    saved = kit.users.get(user.id)
    assert saved is not None
    assert saved.status is AccountStatus.ACTIVE
    assert _revoked(kit) == [False, False]
    assert kit.unit_of_work.commits == commits_before


def test_cuenta_que_ya_no_existe(kit: AuthKit) -> None:
    with pytest.raises(NotAuthenticatedError):
        kit.deactivate_account().execute(DeactivateAccountInput(uuid.uuid4(), PASSWORD))


def test_doble_toque_la_segunda_es_sesion_cerrada(kit: AuthKit) -> None:
    user = kit.add_user()
    kit.deactivate_account().execute(DeactivateAccountInput(user.id, PASSWORD))

    with pytest.raises(NotAuthenticatedError):
        kit.deactivate_account().execute(DeactivateAccountInput(user.id, PASSWORD))


def test_iniciar_sesion_la_reactiva(kit: AuthKit) -> None:  # RN-68
    user = kit.add_user()
    kit.deactivate_account().execute(DeactivateAccountInput(user.id, PASSWORD))

    kit.log_in().execute(LogInInput("ana.rios", PASSWORD, ClientPlatform.WEB, None))

    saved = kit.users.get(user.id)
    assert saved is not None
    assert saved.status is AccountStatus.ACTIVE
