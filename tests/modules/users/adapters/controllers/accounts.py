"""Cuentas reales para las pruebas de la API de users."""

import re

from fastapi.testclient import TestClient

from tests.conftest import FakeEmailSender

PASSWORD = "caballo bateria grapa"


def register_and_log_in(
    api: TestClient,
    outbox: FakeEmailSender,
    username: str,
    first_name: str,
    maternal_surname: str | None = None,
) -> dict[str, str]:
    """Crea y verifica la cuenta, inicia sesión en Android y devuelve los tokens."""
    data = {
        "username": username,
        "email": f"{username}@correo.com",
        "password": PASSWORD,
        "first_name": first_name,
        "paternal_surname": "Ríos",
        "maternal_surname": maternal_surname,
        "birth_date": "2000-05-17",
        "accepts_privacy_policy": True,
    }
    assert api.post("/api/v1/auth/register", json=data).status_code == 201
    match = re.search(r"token=(\S+)", outbox.sent[-1].text)
    assert match, "el correo no trae el enlace"
    verify = api.post("/api/v1/auth/verify-email", json={"token": match.group(1)})
    assert verify.status_code == 204
    login = api.post(
        "/api/v1/auth/login",
        json={"identifier": username, "password": PASSWORD, "platform": "android"},
    )
    assert login.status_code == 200
    tokens: dict[str, str] = login.json()
    return tokens


def bearer(tokens: dict[str, str]) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens['access_token']}"}
