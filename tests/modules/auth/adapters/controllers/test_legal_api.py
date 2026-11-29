"""GET /api/v1/legal/privacy-policy (HU-01 de privacy-policy, RN-50, D84)."""

import psycopg
from fastapi.testclient import TestClient

from tests.conftest import PRIVACY_POLICY_VERSION, FakeEmailSender

POLICY = "/api/v1/legal/privacy-policy"


def test_entrega_la_version_vigente_sin_sesion(client: TestClient) -> None:
    response = client.get(POLICY)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"version", "text"}
    assert body["version"] == PRIVACY_POLICY_VERSION
    assert body["text"].startswith("# Política de privacidad de Memories")
    assert response.headers["cache-control"] == "public, max-age=3600"


def test_la_version_leida_es_la_que_se_guarda_al_registrarse(
    db_client: TestClient, outbox: FakeEmailSender, migrated_db: str
) -> None:
    """RN-50: se acepta la misma versión que la persona pudo leer."""
    version = db_client.get(POLICY).json()["version"]
    data = {
        "username": "ana.rios",
        "email": "ana@correo.com",
        "password": "caballo bateria grapa",
        "first_name": "Ana",
        "paternal_surname": "Ríos",
        "birth_date": "2000-05-17",
        "accepts_privacy_policy": True,
    }
    assert db_client.post("/api/v1/auth/register", json=data).status_code == 201

    with psycopg.connect(migrated_db) as connection:
        [(saved,)] = connection.execute(
            "SELECT policy_version FROM privacy_consent"
        ).fetchall()
    assert saved == version
