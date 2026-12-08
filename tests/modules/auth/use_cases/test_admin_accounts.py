"""Lista y suspensión de cuentas para el superusuario (HU-07 y HU-08 de users, U5b).

RN-02, RN-16, RN-17 y D91.
"""

import uuid
from datetime import timedelta

import pytest

from app.modules.auth.entities.errors import (
    AccountPendingDeletionError,
    CannotSuspendSuperuserError,
)
from app.modules.auth.entities.user import AccountStatus, User
from app.modules.auth.entities.user_session import ClientPlatform
from app.modules.auth.use_cases.errors import (
    AccountNotFoundError,
    NotAuthenticatedError,
)
from app.modules.auth.use_cases.list_accounts import ListAccountsInput
from app.modules.auth.use_cases.log_in import LogInInput
from app.modules.auth.use_cases.ports import AccountFilter
from tests.modules.auth.use_cases.conftest import PASSWORD, AuthKit


def _add_users(kit: AuthKit, count: int) -> list[uuid.UUID]:
    """Ids de las cuentas creadas, de la más nueva a la más antigua."""
    ids = [kit.add_user(username=f"persona{i}").id for i in range(count)]
    return sorted(ids, reverse=True)


# ─── ListAccounts ─────────────────────────────────────────────────────────


def test_lista_por_paginas_sin_repetir(kit: AuthKit) -> None:
    ids = _add_users(kit, 5)

    first = kit.list_accounts().execute(ListAccountsInput(limit=2))
    second = kit.list_accounts().execute(
        ListAccountsInput(limit=2, cursor=first.next_cursor)
    )
    last = kit.list_accounts().execute(
        ListAccountsInput(limit=2, cursor=second.next_cursor)
    )

    assert [u.id for u in first.items + second.items + last.items] == ids
    assert first.next_cursor == ids[1]
    assert last.next_cursor is None


def test_pagina_justa_no_tiene_siguiente(kit: AuthKit) -> None:
    _add_users(kit, 2)

    page = kit.list_accounts().execute(ListAccountsInput(limit=2))

    assert (len(page.items), page.next_cursor) == (2, None)


@pytest.mark.parametrize(("asked", "expected"), [(0, 1), (500, 100)])
def test_el_limite_va_de_1_a_100(kit: AuthKit, asked: int, expected: int) -> None:
    _add_users(kit, 3)
    calls: list[int] = []
    original = kit.users.list_accounts

    def spy(filters: AccountFilter, limit: int, before: uuid.UUID | None) -> list[User]:
        calls.append(limit)
        return original(filters, limit, before)

    kit.users.list_accounts = spy  # type: ignore[method-assign]
    kit.list_accounts().execute(ListAccountsInput(limit=asked))

    assert calls == [expected + 1]


def test_busca_por_usuario_o_correo(kit: AuthKit) -> None:
    kit.add_user(username="ana.rios")
    kit.add_user(username="luis.paz")

    by_name = kit.list_accounts().execute(ListAccountsInput(search="AN"))
    by_email = kit.list_accounts().execute(ListAccountsInput(search="luis.paz@"))
    blank = kit.list_accounts().execute(ListAccountsInput(search=""))

    assert [u.username for u in by_name.items] == ["ana.rios"]
    assert [u.username for u in by_email.items] == ["luis.paz"]
    assert len(blank.items) == 2


def test_filtra_por_estado_y_superusuario(kit: AuthKit) -> None:
    kit.add_user(username="ana")
    luis = kit.add_user(AccountStatus.SUSPENDED, username="luis")
    vic = kit.add_user(username="vic")
    vic.is_superuser = True
    kit.users.save(vic)

    suspended = kit.list_accounts().execute(
        ListAccountsInput(status=AccountStatus.SUSPENDED)
    )
    superusers = kit.list_accounts().execute(ListAccountsInput(is_superuser=True))

    assert [u.id for u in suspended.items] == [luis.id]
    assert [u.username for u in superusers.items] == ["vic"]


def test_suspende_una_cuenta_sin_verificar(kit: AuthKit) -> None:  # D92
    user = kit.add_user(AccountStatus.UNVERIFIED)

    kit.suspend_account().execute(user.id)
    kit.lift_suspension().execute(user.id)

    assert kit.users.users[user.id].status is AccountStatus.UNVERIFIED
    # Su correo puede ser de otra persona: no se le avisa (D92).
    assert kit.outbox.sent == []


# ─── SuspendAccount ───────────────────────────────────────────────────────


def _log_in_twice(kit: AuthKit, username: str) -> None:
    for platform in (ClientPlatform.ANDROID, ClientPlatform.WEB):
        kit.log_in().execute(LogInInput(username, PASSWORD, platform, None))


def test_suspende_cierra_sesiones_y_avisa_por_correo(kit: AuthKit) -> None:
    user = kit.add_user()
    _log_in_twice(kit, "ana.rios")
    commits_before = kit.unit_of_work.commits

    kit.suspend_account().execute(user.id)

    saved = kit.users.get(user.id)
    assert saved is not None
    assert saved.status is AccountStatus.SUSPENDED
    assert saved.suspended_at == kit.clock()
    assert all(s.revoked_at is not None for s in kit.sessions.sessions.values())
    assert kit.unit_of_work.commits == commits_before + 1
    [mail] = kit.outbox.sent
    assert (mail.to, mail.subject) == (
        "ana.rios@correo.com",
        "Tu cuenta de Memories fue suspendida",
    )


def test_suspender_dos_veces_manda_un_solo_correo(kit: AuthKit) -> None:
    user = kit.add_user()
    kit.suspend_account().execute(user.id)
    first_suspension = kit.users.users[user.id].suspended_at
    kit.clock.advance(timedelta(hours=1))
    commits_before = kit.unit_of_work.commits

    kit.suspend_account().execute(user.id)

    assert len(kit.outbox.sent) == 1
    assert kit.unit_of_work.commits == commits_before
    assert kit.users.users[user.id].suspended_at == first_suspension


def test_la_cuenta_suspendida_ya_no_entra(kit: AuthKit) -> None:  # RN-17
    user = kit.add_user()
    _log_in_twice(kit, "ana.rios")
    token = (
        kit.log_in()
        .execute(LogInInput("ana.rios", PASSWORD, ClientPlatform.ANDROID, None))
        .access_token
    )

    kit.suspend_account().execute(user.id)

    with pytest.raises(NotAuthenticatedError):
        kit.authenticate().execute(token)


def test_no_suspende_a_un_superusuario(kit: AuthKit) -> None:
    user = kit.add_user()
    user.is_superuser = True
    kit.users.save(user)

    with pytest.raises(CannotSuspendSuperuserError):
        kit.suspend_account().execute(user.id)

    assert kit.outbox.sent == []


def test_no_suspende_una_cuenta_pendiente_de_eliminacion(kit: AuthKit) -> None:
    user = kit.add_user()
    user.request_deletion(kit.clock())
    kit.users.save(user)

    with pytest.raises(AccountPendingDeletionError):
        kit.suspend_account().execute(user.id)


@pytest.mark.parametrize("use_case", ["suspend_account", "lift_suspension"])
def test_cuenta_que_no_existe(kit: AuthKit, use_case: str) -> None:
    with pytest.raises(AccountNotFoundError):
        getattr(kit, use_case)().execute(uuid.uuid4())


# ─── LiftSuspension ───────────────────────────────────────────────────────


def test_levantar_la_suspension_no_manda_correo(kit: AuthKit) -> None:  # RN-16
    user = kit.add_user()
    user.email_verified_at = kit.clock()  # una cuenta activa ya verificó su correo
    kit.users.save(user)
    kit.suspend_account().execute(user.id)
    kit.outbox.sent.clear()

    kit.lift_suspension().execute(user.id)

    saved = kit.users.get(user.id)
    assert saved is not None
    assert (saved.status, saved.suspended_at) == (AccountStatus.ACTIVE, None)
    assert kit.outbox.sent == []


def test_levantar_sin_suspension_no_hace_nada(kit: AuthKit) -> None:
    user = kit.add_user()
    commits_before = kit.unit_of_work.commits

    kit.lift_suspension().execute(user.id)

    assert kit.unit_of_work.commits == commits_before
    assert kit.users.users[user.id].status is AccountStatus.ACTIVE
