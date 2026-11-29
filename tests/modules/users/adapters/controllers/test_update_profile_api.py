"""PATCH /api/v1/users/me contra PostgreSQL (HU-02, RN-71, RNF-02)."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from tests.conftest import FakeEmailSender
from tests.modules.users.adapters.controllers.accounts import (
    bearer,
    register_and_log_in,
)

ME = "/api/v1/users/me"


def test_cambia_los_nombres_y_get_los_muestra(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana", "Paz")

    response = db_client.patch(
        ME,
        headers=bearer(ana),
        json={"first_name": "  Anita ", "paternal_surname": "Rivas"},
    )

    assert response.status_code == 200
    body = db_client.get(ME, headers=bearer(ana)).json()
    assert response.json() == body
    # Sin espacios alrededor, como en el registro; lo que no llegó no cambia.
    assert (body["first_name"], body["paternal_surname"], body["maternal_surname"]) == (
        "Anita",
        "Rivas",
        "Paz",
    )
    assert body["username"] == "ana.rios"


def test_null_quita_el_apellido_materno(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana", "Paz")

    response = db_client.patch(ME, headers=bearer(ana), json={"maternal_surname": None})

    assert response.status_code == 200
    assert response.json()["maternal_surname"] is None


@pytest.mark.parametrize(
    "body",
    [
        {"first_name": None},
        {"first_name": "   "},
        {"paternal_surname": None},
        {"paternal_surname": "x" * 101},
    ],
)
def test_nombre_o_paterno_vacio_responde_422(
    db_client: TestClient, outbox: FakeEmailSender, body: dict[str, object]
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")

    response = db_client.patch(ME, headers=bearer(ana), json=body)

    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == next(iter(body))
    assert db_client.get(ME, headers=bearer(ana)).json()["first_name"] == "Ana"


def test_fecha_de_nacimiento_no_se_cambia(
    db_client: TestClient, outbox: FakeEmailSender, database_url: str
) -> None:
    """RN-71: la fecha de nacimiento no se cambia después del registro."""
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")

    response = db_client.patch(
        ME,
        headers=bearer(ana),
        json={"first_name": "Anita", "birth_date": "1990-01-01"},
    )

    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "birth_date"
    engine = create_engine(database_url)
    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT birth_date, first_name FROM app_user WHERE username = :u"),
            {"u": "ana.rios"},
        ).one()
    engine.dispose()
    # Nada cambió: ni la fecha ni el nombre que venía en el mismo cuerpo.
    assert tuple(row) == (date(2000, 5, 17), "Ana")


@pytest.mark.parametrize(
    "body", [{"username": "otra.ana"}, {"email": "otra@correo.com"}]
)
def test_usuario_o_correo_no_entran_por_aqui(
    db_client: TestClient, outbox: FakeEmailSender, body: dict[str, str]
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")

    response = db_client.patch(ME, headers=bearer(ana), json=body)

    assert response.status_code == 422
    me = db_client.get(ME, headers=bearer(ana)).json()
    assert (me["username"], me["email"]) == ("ana.rios", "ana.rios@correo.com")


def test_dos_cuentas_cada_una_edita_solo_lo_suyo(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    """RNF-02: el id sale del token; no hay forma de nombrar otra cuenta."""
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    luis = register_and_log_in(db_client, outbox, "luis.paz", "Luis")

    response = db_client.patch(ME, headers=bearer(ana), json={"first_name": "Anita"})
    assert response.status_code == 200

    assert db_client.get(ME, headers=bearer(ana)).json()["first_name"] == "Anita"
    assert db_client.get(ME, headers=bearer(luis)).json()["first_name"] == "Luis"


def test_sin_token_responde_401(db_client: TestClient) -> None:
    response = db_client.patch(ME, json={"first_name": "Anita"})

    assert response.status_code == 401
    assert response.json()["code"] == "not_authenticated"


def test_sesion_cerrada_responde_401(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    logout = db_client.post(
        "/api/v1/auth/logout", json={"refresh_token": ana["refresh_token"]}
    )
    assert logout.status_code == 204

    response = db_client.patch(ME, headers=bearer(ana), json={"first_name": "Anita"})

    assert (response.status_code, response.json()["code"]) == (401, "not_authenticated")


def test_cuerpo_vacio_no_cambia_nada(
    db_client: TestClient, outbox: FakeEmailSender
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana", "Paz")

    response = db_client.patch(ME, headers=bearer(ana), json={})

    assert response.status_code == 200
    assert response.json()["maternal_surname"] == "Paz"
