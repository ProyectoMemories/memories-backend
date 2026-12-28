from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.shared.frameworks.config import Settings
from tests.conftest import (
    DATABASE_URL,
    PRIVACY_POLICY_VERSION,
    SECRET_KEY,
    WEB_APP_ORIGIN,
)

_REQUIRED: dict[str, Any] = {
    "database_url": DATABASE_URL,
    "secret_key": SECRET_KEY,
    "privacy_policy_version": PRIVACY_POLICY_VERSION,
}


@pytest.mark.parametrize(
    "origin",
    ["*", "localhost:3000", "http://localhost:3000/", "http://a.com,http://b.com"],
)
def test_rechaza_origenes_invalidos(origin: str) -> None:
    with pytest.raises(ValidationError):
        Settings(web_app_origin=origin, **_REQUIRED)


def test_rechaza_entorno_desconocido() -> None:
    with pytest.raises(ValidationError):
        # "staging" no es un entorno válido: la prueba lo pasa a propósito.
        Settings(app_env="staging", web_app_origin=WEB_APP_ORIGIN, **_REQUIRED)  # type: ignore[arg-type]


def test_rechaza_url_de_base_sin_psycopg() -> None:
    with pytest.raises(ValidationError):
        Settings(
            **{
                **_REQUIRED,
                "database_url": "postgresql://memories:memories@localhost:5432/x",
            },
            web_app_origin=WEB_APP_ORIGIN,
        )


def test_rechaza_clave_secreta_corta() -> None:
    with pytest.raises(ValidationError):
        Settings(**{**_REQUIRED, "secret_key": "corta"}, web_app_origin=WEB_APP_ORIGIN)


def test_cors_acepta_el_origen_de_la_app_web(client: TestClient) -> None:
    response = client.options(
        "/health",
        headers={"Origin": WEB_APP_ORIGIN, "Access-Control-Request-Method": "GET"},
    )

    assert response.headers["access-control-allow-origin"] == WEB_APP_ORIGIN
    assert response.headers["access-control-allow-credentials"] == "true"


def test_cors_no_acepta_otros_origenes(client: TestClient) -> None:
    response = client.get("/health", headers={"Origin": "https://evil.example"})

    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize("url", ["file:///etc/passwd", "nominatim.openstreetmap.org"])
def test_el_buscador_de_lugares_solo_por_http(url: str) -> None:
    with pytest.raises(ValidationError):
        Settings(web_app_origin=WEB_APP_ORIGIN, geocoder_base_url=url, **_REQUIRED)


def test_el_buscador_de_lugares_por_defecto_es_nominatim_sin_contacto(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Sin el .env ni el entorno de quien corre las pruebas: ahí va su contacto.
    monkeypatch.delenv("GEOCODER_BASE_URL", raising=False)
    monkeypatch.delenv("GEOCODER_CONTACT", raising=False)
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        web_app_origin=WEB_APP_ORIGIN,
        **_REQUIRED,
    )
    assert settings.geocoder_base_url == "https://nominatim.openstreetmap.org"
    assert settings.geocoder_contact == ""


def test_los_topes_de_los_recuerdos_por_defecto(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in (
        "MAX_MEMORIES_PER_USER",
        "MAX_PHOTOS_PER_MEMORY",
        "MEMORY_GENERATION_TIMEOUT_MINUTES",
    ):
        monkeypatch.delenv(name, raising=False)
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        web_app_origin=WEB_APP_ORIGIN,
        **_REQUIRED,
    )
    assert settings.max_memories_per_user == 200  # RN-59, provisional (D108)
    assert settings.max_photos_per_memory == 10  # RN-31
    assert settings.memory_generation_timeout_minutes == 10


@pytest.mark.parametrize("field", ["max_memories_per_user", "max_photos_per_memory"])
def test_los_topes_de_los_recuerdos_no_pueden_ser_cero(field: str) -> None:
    with pytest.raises(ValidationError):
        Settings(web_app_origin=WEB_APP_ORIGIN, **({field: 0} | _REQUIRED))


@pytest.mark.parametrize(
    ("field", "value"),
    [("max_photos_per_memory", 11), ("memory_generation_timeout_minutes", 61)],
)
def test_los_recuerdos_no_pasan_de_sus_maximos(field: str, value: int) -> None:
    # 10 fotos: las plantillas del collage (P2). 60 minutos: la limpieza de
    # páginas espera una hora.
    with pytest.raises(ValidationError):
        Settings(web_app_origin=WEB_APP_ORIGIN, **({field: value} | _REQUIRED))
