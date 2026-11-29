"""ChangeUsername con dobles en memoria (HU-03 de users, RN-09, D83)."""

import uuid

import pytest

from app.modules.auth.entities.errors import UsernameTakenError
from app.modules.auth.use_cases.change_username import ChangeUsernameInput
from app.modules.auth.use_cases.errors import NotAuthenticatedError
from tests.modules.auth.use_cases.conftest import AuthKit


def test_cambia_el_usuario_y_confirma(kit: AuthKit) -> None:
    ana = kit.add_user()

    kit.change_username().execute(ChangeUsernameInput(ana.id, "ana.nueva"))

    saved = kit.users.get(ana.id)
    assert saved is not None
    assert saved.username == "ana.nueva"
    assert kit.unit_of_work.commits == 1
    # Se entra con el nuevo, no con el viejo (RN-06).
    assert kit.users.get_by_login("ana.nueva") is not None
    assert kit.users.get_by_login("ana.rios") is None


def test_usuario_de_otra_cuenta_no_cambia_nada(kit: AuthKit) -> None:
    ana = kit.add_user()
    kit.add_user(username="luis.paz")

    with pytest.raises(UsernameTakenError):
        kit.change_username().execute(ChangeUsernameInput(ana.id, "Luis.Paz"))

    saved = kit.users.get(ana.id)
    assert saved is not None
    assert saved.username == "ana.rios"
    assert kit.unit_of_work.commits == 0


def test_mismo_usuario_no_guarda(kit: AuthKit) -> None:
    ana = kit.add_user()

    kit.change_username().execute(ChangeUsernameInput(ana.id, "ana.rios"))

    assert kit.unit_of_work.commits == 0


def test_otras_mayusculas_del_propio_si_se_guardan(kit: AuthKit) -> None:
    ana = kit.add_user()

    kit.change_username().execute(ChangeUsernameInput(ana.id, "Ana.Rios"))

    saved = kit.users.get(ana.id)
    assert saved is not None
    assert saved.username == "Ana.Rios"


def test_cuenta_que_ya_no_existe(kit: AuthKit) -> None:
    with pytest.raises(NotAuthenticatedError):
        kit.change_username().execute(ChangeUsernameInput(uuid.uuid4(), "nadie"))
