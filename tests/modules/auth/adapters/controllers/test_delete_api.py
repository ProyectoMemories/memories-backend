"""POST /api/v1/auth/account/delete contra PostgreSQL (HU-05 de users, U4).

RF-26, RN-14, D88 y RNF-02 (dos cuentas).
"""

from fastapi.testclient import TestClient
from httpx2 import Response

from app.modules.auth.adapters.presenters.refresh_cookie import REFRESH_COOKIE
from tests.conftest import FakeEmailSender
from tests.modules.users.adapters.controllers.accounts import (
    PASSWORD,
    bearer,
    register_and_log_in,
)

DELETE = "/api/v1/auth/account/delete"
ME = "/api/v1/users/me"


def _delete(
    api: TestClient, tokens: dict[str, str] | None, password: str = PASSWORD
) -> Response:
    headers = bearer(tokens) if tokens else {}
    return api.post(DELETE, headers=headers, json={"current_password": password})


def _login(api: TestClient, identifier: str) -> Response:
    body = {"identifier": identifier, "password": PASSWORD, "platform": "android"}
    return api.post("/api/v1/auth/login", json=body)


def _refresh(api: TestClient, tokens: dict[str, str]) -> Response:
    body = {"refresh_token": tokens["refresh_token"]}
    return api.post("/api/v1/auth/refresh", json=body)


def test_queda_pendiente_y_corta_los_tokens_de_antes(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    other_device = _login(db_client, "ana.rios").json()

    response = _delete(db_client, ana)

    assert response.status_code == 204
    # En web se borra la cookie de renovación: la cabecera la vence.
    cookie = response.headers.get("set-cookie", "")
    assert cookie.startswith(f"{REFRESH_COOKIE}=")
    assert "Max-Age=0" in cookie
    # Todas las sesiones, también la del otro dispositivo.
    for tokens in (ana, other_device):
        assert db_client.get(ME, headers=bearer(tokens)).status_code == 401
        assert _refresh(db_client, tokens).status_code == 401


def test_iniciar_sesion_cancela_la_eliminacion(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:  # RN-14
    register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    ana = _login(db_client, "ana.rios").json()
    assert _delete(db_client, ana).status_code == 204

    login = _login(db_client, "ana.rios@correo.com")

    assert login.status_code == 200
    me = db_client.get(ME, headers=bearer(login.json()))
    assert (me.status_code, me.json()["username"]) == (200, "ana.rios")


def test_contrasena_incorrecta_responde_422_y_sigue_activa(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")

    response = _delete(db_client, ana, "otra frase cualquiera")

    assert (response.status_code, response.json()["code"]) == (
        422,
        "current_password_incorrect",
    )
    assert db_client.get(ME, headers=bearer(ana)).status_code == 200


def test_contrasena_vacia_responde_422(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")

    response = _delete(db_client, ana, "")

    assert (response.status_code, response.json()["code"]) == (422, "validation_error")
    assert db_client.get(ME, headers=bearer(ana)).status_code == 200


def test_dos_cuentas_solo_se_elimina_la_propia(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    """RNF-02: el id sale del token; la sesión de la otra cuenta sigue."""
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    luis = register_and_log_in(db_client, outbox, "luis.paz", "Luis")

    assert _delete(db_client, ana).status_code == 204

    assert db_client.get(ME, headers=bearer(luis)).status_code == 200
    assert _refresh(db_client, luis).status_code == 200


def test_su_usuario_y_su_correo_siguen_ocupados(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    assert _delete(db_client, ana).status_code == 204

    data = {
        "username": "ana.rios",
        "email": "otra@correo.com",
        "password": PASSWORD,
        "first_name": "Otra",
        "paternal_surname": "Persona",
        "birth_date": "2000-01-01",
        "accepts_privacy_policy": True,
    }
    response = db_client.post("/api/v1/auth/register", json=data)

    assert (response.status_code, response.json()["code"]) == (409, "username_taken")


def test_sin_sesion_responde_401(db_client: TestClient) -> None:
    response = _delete(db_client, None)

    assert (response.status_code, response.json()["code"]) == (401, "not_authenticated")


def test_sexto_intento_en_un_minuto_responde_429(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    for _ in range(5):
        assert _delete(db_client, ana, "otra frase cualquiera").status_code == 422

    response = _delete(db_client, ana, "otra frase cualquiera")

    assert (response.status_code, response.json()["code"]) == (429, "too_many_requests")
