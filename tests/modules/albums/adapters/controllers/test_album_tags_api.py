"""/api/v1/albums/{id}/tags contra PostgreSQL (A2: HU-06 a HU-09; RN-72 a RN-75,
D60, D94, RNF-02). Los editores y lectores llegan con compartir; sus casos se
prueban en los casos de uso."""

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from tests.conftest import FakeEmailSender
from tests.modules.users.adapters.controllers.accounts import (
    bearer,
    register_and_log_in,
)

ALBUMS = "/api/v1/albums"
CUSCO = {"name": "Viaje a Cusco", "base_category": "travel"}


def _create(api: TestClient, tokens: dict[str, str]) -> str:
    response = api.post(ALBUMS, headers=bearer(tokens), json=CUSCO)
    assert response.status_code == 201, response.text
    album_id: str = response.json()["id"]
    return album_id


def _tag(api: TestClient, tokens: dict[str, str], album_id: str, name: str) -> Any:
    return api.post(
        f"{ALBUMS}/{album_id}/tags", headers=bearer(tokens), json={"name": name}
    )


def _tags_in_db(database_url: str) -> list[str]:
    engine = create_engine(database_url)
    with engine.connect() as connection:
        names = list(connection.scalars(text("SELECT name FROM tag ORDER BY name")))
    engine.dispose()
    return names


@pytest.fixture
def ana(db_client: TestClient, outbox: FakeEmailSender) -> dict[str, str]:
    return register_and_log_in(db_client, outbox, "ana.rios", "Ana")


@pytest.fixture
def luis(db_client: TestClient, outbox: FakeEmailSender) -> dict[str, str]:
    return register_and_log_in(db_client, outbox, "luis.paz", "Luis")


def test_pone_etiquetas_en_minusculas_y_sin_numeral(
    db_client: TestClient, ana: dict[str, str]
) -> None:  # HU-06, RN-73
    album_id = _create(db_client, ana)

    _tag(db_client, ana, album_id, "viaje")
    response = _tag(db_client, ana, album_id, " #Cusco ")

    assert response.status_code == 200
    assert response.json() == {
        "tags": [
            {"name": "cusco", "removable": True},
            {"name": "viaje", "removable": True},
        ]
    }


def test_poner_la_misma_etiqueta_no_la_repite(
    db_client: TestClient, ana: dict[str, str]
) -> None:
    album_id = _create(db_client, ana)

    first = _tag(db_client, ana, album_id, "cusco")
    again = _tag(db_client, ana, album_id, "CUSCO")

    assert again.status_code == 200
    assert again.json() == first.json()


@pytest.mark.parametrize(
    "name", ["", "#", "dos palabras", "guion-medio", "x" * 51, "x" * 201]
)
def test_etiqueta_mal_formada_da_422(
    db_client: TestClient, ana: dict[str, str], name: str
) -> None:
    album_id = _create(db_client, ana)

    response = _tag(db_client, ana, album_id, name)

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


def test_acentos_y_enie_se_aceptan(db_client: TestClient, ana: dict[str, str]) -> None:
    album_id = _create(db_client, ana)

    response = _tag(db_client, ana, album_id, "Año_Perú")

    assert response.json()["tags"] == [{"name": "año_perú", "removable": True}]


def test_el_detalle_trae_las_etiquetas_y_la_lista_no(
    db_client: TestClient, ana: dict[str, str]
) -> None:  # HU-07
    album_id = _create(db_client, ana)
    _tag(db_client, ana, album_id, "cusco")
    url = f"{ALBUMS}/{album_id}"

    detail = db_client.get(url, headers=bearer(ana)).json()
    edited = db_client.patch(url, headers=bearer(ana), json={"name": "Cusco"}).json()
    listed = db_client.get(ALBUMS, headers=bearer(ana)).json()["items"][0]

    expected = [{"name": "cusco", "removable": True}]
    assert (detail["tags"], edited["tags"]) == (expected, expected)
    assert "tags" not in listed


def test_quitar_la_ultima_borra_la_etiqueta(
    db_client: TestClient, ana: dict[str, str], database_url: str
) -> None:  # HU-08, RN-74
    album_id = _create(db_client, ana)
    _tag(db_client, ana, album_id, "cusco")

    response = db_client.delete(f"{ALBUMS}/{album_id}/tags/Cusco", headers=bearer(ana))

    assert response.status_code == 204
    detail = db_client.get(f"{ALBUMS}/{album_id}", headers=bearer(ana)).json()
    assert detail["tags"] == []
    assert _tags_in_db(database_url) == []


def test_quitar_una_que_no_estaba_da_204(
    db_client: TestClient, ana: dict[str, str]
) -> None:
    album_id = _create(db_client, ana)

    response = db_client.delete(f"{ALBUMS}/{album_id}/tags/lima", headers=bearer(ana))

    assert response.status_code == 204


def test_quitar_con_nombre_mal_formado_da_422(
    db_client: TestClient, ana: dict[str, str]
) -> None:
    album_id = _create(db_client, ana)

    response = db_client.delete(
        f"{ALBUMS}/{album_id}/tags/guion-medio", headers=bearer(ana)
    )

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_tag"


def test_dos_cuentas_comparten_la_etiqueta_sin_tocarse(
    db_client: TestClient,
    ana: dict[str, str],
    luis: dict[str, str],
    database_url: str,
) -> None:  # RNF-02, RN-74
    ana_album = _create(db_client, ana)
    luis_album = _create(db_client, luis)
    _tag(db_client, ana, ana_album, "cusco")
    _tag(db_client, luis, luis_album, "cusco")

    db_client.delete(f"{ALBUMS}/{ana_album}/tags/cusco", headers=bearer(ana))

    luis_detail = db_client.get(f"{ALBUMS}/{luis_album}", headers=bearer(luis))
    assert luis_detail.json()["tags"] == [{"name": "cusco", "removable": True}]
    assert _tags_in_db(database_url) == ["cusco"]


def test_otra_cuenta_no_pone_ni_quita(
    db_client: TestClient, ana: dict[str, str], luis: dict[str, str]
) -> None:  # RNF-02, D60
    album_id = _create(db_client, ana)
    _tag(db_client, ana, album_id, "cusco")

    responses = [
        _tag(db_client, luis, album_id, "mio"),
        db_client.delete(f"{ALBUMS}/{album_id}/tags/cusco", headers=bearer(luis)),
        _tag(db_client, luis, str(uuid.uuid4()), "mio"),
    ]

    assert [r.status_code for r in responses] == [404, 404, 404]
    assert {r.json()["code"] for r in responses} == {"not_found"}
    detail = db_client.get(f"{ALBUMS}/{album_id}", headers=bearer(ana)).json()
    assert detail["tags"] == [{"name": "cusco", "removable": True}]


def test_sin_sesion_da_401(db_client: TestClient) -> None:
    url = f"{ALBUMS}/{uuid.uuid4()}/tags"
    responses = [
        db_client.post(url, json={"name": "cusco"}),
        db_client.delete(f"{url}/cusco"),
    ]

    assert [r.status_code for r in responses] == [401, 401]


def test_no_pasa_de_10_etiquetas(
    db_client: TestClient, ana: dict[str, str]
) -> None:  # HU-09, RN-75
    album_id = _create(db_client, ana)
    for n in range(10):
        assert _tag(db_client, ana, album_id, f"t{n}").status_code == 200

    response = _tag(db_client, ana, album_id, "once")

    assert response.status_code == 422
    assert response.json()["code"] == "too_many_tags"
    detail = db_client.get(f"{ALBUMS}/{album_id}", headers=bearer(ana)).json()
    assert len(detail["tags"]) == 10
    assert "once" not in _names(detail)


def test_con_10_repetir_una_responde_200(
    db_client: TestClient, ana: dict[str, str]
) -> None:  # HU-09
    album_id = _create(db_client, ana)
    for n in range(10):
        _tag(db_client, ana, album_id, f"t{n}")

    response = _tag(db_client, ana, album_id, "#T3")

    assert response.status_code == 200
    assert len(response.json()["tags"]) == 10


def test_con_10_quitar_una_deja_poner_otra(
    db_client: TestClient, ana: dict[str, str]
) -> None:  # HU-09
    album_id = _create(db_client, ana)
    for n in range(10):
        _tag(db_client, ana, album_id, f"t{n}")

    removed = db_client.delete(f"{ALBUMS}/{album_id}/tags/t0", headers=bearer(ana))
    response = _tag(db_client, ana, album_id, "nueva")

    assert removed.status_code == 204
    assert response.status_code == 200
    assert "nueva" in _names(response.json())


def _names(body: dict[str, Any]) -> list[str]:
    return [tag["name"] for tag in body["tags"]]
