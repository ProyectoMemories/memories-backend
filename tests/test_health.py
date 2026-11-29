import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.modules.auth.adapters.services.privacy_policy_files import (
    PrivacyPolicyNotFoundError,
)
from tests.conftest import FakeEmailSender, make_settings


def test_health_responde_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_aparece_en_openapi(client: TestClient) -> None:
    # El frontend genera su cliente desde este documento (D57).
    paths = client.get("/openapi.json").json()["paths"]

    assert "/health" in paths


def test_no_arranca_si_falta_el_texto_de_la_politica() -> None:
    """D84: no se pide aceptar una versión de la política que nadie puede leer."""
    settings = make_settings().model_copy(update={"privacy_policy_version": "2099-01"})

    with pytest.raises(PrivacyPolicyNotFoundError, match="2099-01"):
        create_app(settings, email_sender=FakeEmailSender())
