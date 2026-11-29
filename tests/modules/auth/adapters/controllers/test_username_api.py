"""PATCH /api/v1/auth/username contra PostgreSQL (HU-03 de users, D83, RNF-02)."""

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from tests.conftest import FakeEmailSender
from tests.modules.users.adapters.controllers.accounts import (
    PASSWORD,
    bearer,
    register_and_log_in,
)

USERNAME = "/api/v1/auth/username"
ME = "/api/v1/users/me"


def _change(api: TestClient, tokens: dict[str, str] | None, username: str) -> Response:
    headers = bearer(tokens) if tokens else {}
    return api.patch(USERNAME, headers=headers, json={"username": username})


def _login(api: TestClient, identifier: str) -> Response:
    body = {"identifier": identifier, "password": PASSWORD, "platform": "android"}
    return api.post("/api/v1/auth/login", json=body)


def test_cambia_y_se_entra_con_el_nuevo(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")

    assert _change(db_client, ana, "ana.nueva").status_code == 204

    # La sesión sigue abierta y el perfil ya muestra el nuevo.
    assert db_client.get(ME, headers=bearer(ana)).json()["username"] == "ana.nueva"
    assert _login(db_client, "ana.nueva").status_code == 200
    assert _login(db_client, "ana.rios").json()["code"] == "invalid_credentials"


def test_usuario_de_otra_cuenta_responde_409(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    register_and_log_in(db_client, outbox, "luis.paz", "Luis")

    response = _change(db_client, ana, "LUIS.PAZ")

    assert (response.status_code, response.json()["code"]) == (409, "username_taken")
    assert db_client.get(ME, headers=bearer(ana)).json()["username"] == "ana.rios"


def test_dos_cuentas_solo_cambia_la_propia(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    """RNF-02: el id sale del token; la otra cuenta queda igual."""
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    luis = register_and_log_in(db_client, outbox, "luis.paz", "Luis")

    assert _change(db_client, ana, "ana.nueva").status_code == 204

    assert db_client.get(ME, headers=bearer(luis)).json()["username"] == "luis.paz"


def test_mismo_usuario_con_otras_mayusculas(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")

    assert _change(db_client, ana, "Ana.Rios").status_code == 204
    assert db_client.get(ME, headers=bearer(ana)).json()["username"] == "Ana.Rios"


@pytest.mark.parametrize(
    ("username", "message"),
    [
        ("ab", "Debe tener entre 3 y 30 caracteres."),
        ("ana rios", "Solo puede tener letras sin tilde, números, '.' y '_'."),
        (".ana", "No puede empezar ni terminar con '.'."),
        ("ana..rios", "No puede tener dos '.' seguidos."),
    ],
)
def test_formato_de_rn10_responde_422(
    db_client: TestClient, outbox: FakeEmailSender, username: str, message: str
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")

    response = _change(db_client, ana, username)

    assert response.status_code == 422
    assert response.json()["errors"][0]["message"] == message


def test_sin_sesion_responde_401(db_client: TestClient) -> None:
    response = _change(db_client, None, "ana.nueva")

    assert (response.status_code, response.json()["code"]) == (401, "not_authenticated")


def test_sexto_intento_en_un_minuto_responde_429(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    register_and_log_in(db_client, outbox, "luis.paz", "Luis")
    for _ in range(5):
        assert _change(db_client, ana, "luis.paz").status_code == 409

    response = _change(db_client, ana, "luis.paz")

    assert (response.status_code, response.json()["code"]) == (429, "too_many_requests")


def test_mismo_usuario_exacto_responde_204(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")

    assert _change(db_client, ana, "ana.rios").status_code == 204


def test_sesion_cerrada_responde_401(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    logout = db_client.post(
        "/api/v1/auth/logout", json={"refresh_token": ana["refresh_token"]}
    )
    assert logout.status_code == 204

    response = _change(db_client, ana, "ana.nueva")

    assert (response.status_code, response.json()["code"]) == (401, "not_authenticated")
