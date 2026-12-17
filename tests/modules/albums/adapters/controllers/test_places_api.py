"""Buscador de lugares por HTTP (A4b, HU-24, D99 P1 y P2).

El buscador es el doble `geocoder` de conftest: nunca se llama a Nominatim.
"""

import pytest
from fastapi.testclient import TestClient

from tests.conftest import FakeEmailSender
from tests.modules.albums.adapters.controllers.album_accounts import Tokens
from tests.modules.albums.use_cases.place_fakes import MACHU, FakeGeocoder
from tests.modules.users.adapters.controllers.accounts import (
    bearer,
    register_and_log_in,
)

PLACES = "/api/v1/places"


@pytest.fixture
def ana(db_client: TestClient, outbox: FakeEmailSender) -> Tokens:
    return register_and_log_in(db_client, outbox, "ana.rios", "Ana")


def test_busca_y_devuelve_nombre_detalle_y_coordenadas(
    db_client: TestClient, ana: Tokens, geocoder: FakeGeocoder
) -> None:
    response = db_client.get(PLACES, params={"q": "Machu Picchu"}, headers=bearer(ana))

    assert response.status_code == 200, response.text
    assert response.json() == {
        "items": [
            {
                "name": "Machu Picchu",
                "detail": "Aguas Calientes, Cusco, Perú",
                "latitude": -13.1631,
                "longitude": -72.545,
            }
        ]
    }
    assert geocoder.searches == ["machu picchu"]


def test_tocar_el_mapa_devuelve_el_lugar_con_ese_punto(
    db_client: TestClient, ana: Tokens
) -> None:
    response = db_client.get(
        f"{PLACES}/reverse",
        params={"lat": -13.16314149, "lon": -72.5458},
        headers=bearer(ana),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["name"] == MACHU.name
    assert (body["latitude"], body["longitude"]) == (-13.163141, -72.5458)


def test_un_punto_sin_nombre_es_404(
    db_client: TestClient, ana: Tokens, geocoder: FakeGeocoder
) -> None:
    geocoder.places = []
    response = db_client.get(
        f"{PLACES}/reverse", params={"lat": 0, "lon": -150}, headers=bearer(ana)
    )
    assert response.status_code == 404
    assert response.json()["code"] == "place_not_found"


def test_el_buscador_caido_es_503(
    db_client: TestClient, ana: Tokens, geocoder: FakeGeocoder
) -> None:
    geocoder.failing = True
    response = db_client.get(PLACES, params={"q": "Cusco"}, headers=bearer(ana))
    assert response.status_code == 503
    assert response.json()["code"] == "place_search_unavailable"


@pytest.mark.parametrize(
    "params",
    [
        {"q": "a"},
        {"q": "x" * 101},
        {"q": "   "},
        {"q": " a "},
        {},
    ],
)
def test_una_busqueda_mal_formada_es_422(
    db_client: TestClient, ana: Tokens, params: dict[str, str]
) -> None:
    response = db_client.get(PLACES, params=params, headers=bearer(ana))
    assert response.status_code == 422


@pytest.mark.parametrize(
    "params", [{"lat": 91, "lon": 0}, {"lat": 0, "lon": -181}, {"lat": 0}]
)
def test_un_punto_fuera_del_mapa_es_422(
    db_client: TestClient, ana: Tokens, params: dict[str, float]
) -> None:
    response = db_client.get(f"{PLACES}/reverse", params=params, headers=bearer(ana))
    assert response.status_code == 422


def test_sin_sesion_es_401(db_client: TestClient, geocoder: FakeGeocoder) -> None:
    search = db_client.get(PLACES, params={"q": "Cusco"})
    reverse = db_client.get(f"{PLACES}/reverse", params={"lat": 0, "lon": 0})
    assert (search.status_code, reverse.status_code) == (401, 401)
    assert geocoder.searches == []


def test_la_busqueda_11_del_minuto_es_429_por_cuenta(
    db_client: TestClient, outbox: FakeEmailSender, ana: Tokens
) -> None:
    for i in range(10):
        ok = db_client.get(PLACES, params={"q": f"lugar {i}"}, headers=bearer(ana))
        assert ok.status_code == 200, ok.text

    eleventh = db_client.get(
        f"{PLACES}/reverse", params={"lat": 1, "lon": 1}, headers=bearer(ana)
    )
    luis = register_and_log_in(db_client, outbox, "luis.paz", "Luis")
    other = db_client.get(PLACES, params={"q": "Cusco"}, headers=bearer(luis))

    assert eleventh.status_code == 429
    assert eleventh.json()["code"] == "too_many_place_searches"
    assert int(eleventh.headers["Retry-After"]) >= 1
    assert other.status_code == 200


def test_lo_mal_formado_no_cuenta_para_el_limite(
    db_client: TestClient, ana: Tokens
) -> None:
    for _ in range(12):
        bad = db_client.get(PLACES, params={"q": "  a  "}, headers=bearer(ana))
        assert bad.status_code == 422
    ok = db_client.get(PLACES, params={"q": "Cusco"}, headers=bearer(ana))
    assert ok.status_code == 200


def test_mientras_busca_no_ocupa_una_conexion_de_base(
    db_client: TestClient, ana: Tokens, geocoder: FakeGeocoder
) -> None:
    pool = db_client.app.state.sessionmaker.kw["bind"].pool  # type: ignore[attr-defined]
    seen: list[int] = []
    geocoder.on_call = lambda: seen.append(pool.checkedout())

    db_client.get(PLACES, params={"q": "Cusco"}, headers=bearer(ana))
    db_client.get(f"{PLACES}/reverse", params={"lat": 1, "lon": 1}, headers=bearer(ana))

    assert seen == [0, 0]
