"""GET /api/v1/users/me contra PostgreSQL (HU-01, RNF-02)."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from app.modules.auth.adapters.services.jwt_tokens import JwtAccessTokens
from tests.conftest import SECRET_KEY, FakeEmailSender
from tests.modules.users.adapters.controllers.accounts import (
    bearer,
    register_and_log_in,
)

ME = "/api/v1/users/me"


def test_devuelve_mis_datos_y_nada_mas(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    tokens = register_and_log_in(
        db_client, outbox, "ana.rios", "Ana", maternal_surname="Paz"
    )

    response = db_client.get(ME, headers=bearer(tokens))

    assert response.status_code == 200
    body = response.json()
    # Sin fecha de nacimiento, hash ni estado (privacidad).
    assert set(body) == {
        "id",
        "username",
        "email",
        "first_name",
        "paternal_surname",
        "maternal_surname",
        "is_superuser",
    }
    assert body["is_superuser"] is False
    assert body["username"] == "ana.rios"
    assert body["email"] == "ana.rios@correo.com"
    assert (body["first_name"], body["paternal_surname"], body["maternal_surname"]) == (
        "Ana",
        "Ríos",
        "Paz",
    )


def test_apellido_materno_vacio_llega_como_null(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    tokens = register_and_log_in(db_client, outbox, "ana.rios", "Ana")

    body = db_client.get(ME, headers=bearer(tokens)).json()

    assert body["maternal_surname"] is None


def test_dos_cuentas_cada_una_ve_solo_lo_suyo(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    """RNF-02: no hay forma de pedir el perfil de otra cuenta."""
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    luis = register_and_log_in(db_client, outbox, "luis.paz", "Luis")

    ana_body = db_client.get(ME, headers=bearer(ana)).json()
    luis_body = db_client.get(ME, headers=bearer(luis)).json()

    assert (ana_body["username"], ana_body["first_name"]) == ("ana.rios", "Ana")
    assert (luis_body["username"], luis_body["first_name"]) == ("luis.paz", "Luis")
    assert ana_body["id"] != luis_body["id"]


def test_sin_token_responde_401(db_client: TestClient) -> None:
    response = db_client.get(ME)

    assert response.status_code == 401
    assert response.json()["code"] == "not_authenticated"


@pytest.mark.parametrize("token", ["no-es-un-jwt", "a.b.c"])
def test_token_invalido_responde_401(db_client: TestClient, token: str) -> None:
    response = db_client.get(ME, headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["code"] == "not_authenticated"


def test_token_vencido_pide_renovar(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    """La app renueva el token solo con access_token_expired (D56)."""
    tokens = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    claims = jwt.decode(tokens["access_token"], options={"verify_signature": False})
    expired = JwtAccessTokens(SECRET_KEY).create(
        uuid.UUID(claims["sub"]),
        uuid.UUID(claims["sid"]),
        timedelta(minutes=15),
        datetime.now(UTC) - timedelta(hours=1),
    )

    response = db_client.get(ME, headers={"Authorization": f"Bearer {expired}"})

    assert response.status_code == 401
    assert response.json()["code"] == "access_token_expired"


def test_sesion_cerrada_responde_401(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    """Cerrar sesión corta también el token de acceso (RN-67)."""
    tokens = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    logout = db_client.post(
        "/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]}
    )
    assert logout.status_code == 204

    response = db_client.get(ME, headers=bearer(tokens))

    assert response.status_code == 401
    assert response.json()["code"] == "not_authenticated"
