"""/api/v1/albums contra PostgreSQL (A1: HU-01 a HU-05; RN-21, RN-26, D60, RNF-02)."""

import uuid
from datetime import datetime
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
CUSCO = {
    "name": "  Viaje a Cusco ",
    "base_category": "travel",
    "description": "Con la promo",
    "date_start": "2026-07-20",
    "date_end": "2026-07-27",
}


def _create(api: TestClient, tokens: dict[str, str], **fields: Any) -> dict[str, Any]:
    response = api.post(ALBUMS, headers=bearer(tokens), json={**CUSCO, **fields})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


@pytest.fixture
def ana(db_client: TestClient, outbox: FakeEmailSender) -> dict[str, str]:
    return register_and_log_in(db_client, outbox, "ana.rios", "Ana")


@pytest.fixture
def luis(db_client: TestClient, outbox: FakeEmailSender) -> dict[str, str]:
    return register_and_log_in(db_client, outbox, "luis.paz", "Luis")


def test_crea_y_lee_el_album(db_client: TestClient, ana: dict[str, str]) -> None:
    created = _create(db_client, ana)

    assert created["name"] == "Viaje a Cusco"
    assert created["role"] == "owner"
    assert (created["base_category"], created["custom_category"]) == ("travel", None)
    assert (created["date_start"], created["date_end"]) == ("2026-07-20", "2026-07-27")
    assert "owner_id" not in created
    got = db_client.get(f"{ALBUMS}/{created['id']}", headers=bearer(ana))
    assert got.status_code == 200
    assert got.json() == created


def test_categoria_propia_y_fecha_unica(
    db_client: TestClient, ana: dict[str, str]
) -> None:
    created = _create(
        db_client,
        ana,
        base_category=None,
        custom_category=" Mascotas ",
        date_end="2026-07-20",
    )

    assert created["custom_category"] == "Mascotas"
    assert created["base_category"] is None
    assert created["date_end"] is None  # inicio y fin el mismo día


@pytest.mark.parametrize(
    "fields",
    [
        {"name": "   "},
        {"name": "x" * 101},
        {"base_category": None},
        {"custom_category": "Mascotas"},
        {"base_category": "pets"},
        {"base_category": None, "custom_category": "x" * 51},
        {"description": "x" * 501},
        {"date_start": None},
        {"date_end": "2026-07-19"},
        {"owner_id": str(uuid.uuid4())},
    ],
)
def test_datos_invalidos_dan_422(
    db_client: TestClient, ana: dict[str, str], fields: dict[str, Any]
) -> None:
    response = db_client.post(ALBUMS, headers=bearer(ana), json={**CUSCO, **fields})

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


def test_nombre_repetido_da_409_pero_otra_cuenta_puede_usarlo(
    db_client: TestClient, ana: dict[str, str], luis: dict[str, str]
) -> None:  # RN-21
    _create(db_client, ana)

    again = db_client.post(
        ALBUMS, headers=bearer(ana), json={**CUSCO, "name": "VIAJE A CUSCO"}
    )

    assert again.status_code == 409
    assert again.json()["code"] == "album_name_taken"
    _create(db_client, luis)


def test_lista_por_paginas_del_mas_nuevo(
    db_client: TestClient, ana: dict[str, str]
) -> None:
    ids = [_create(db_client, ana, name=f"Álbum {n}")["id"] for n in range(3)]

    first = db_client.get(ALBUMS, headers=bearer(ana), params={"limit": 2}).json()
    rest = db_client.get(
        ALBUMS,
        headers=bearer(ana),
        params={"limit": 2, "cursor": first["next_cursor"]},
    ).json()

    assert [a["id"] for a in first["items"] + rest["items"]] == ids[::-1]
    assert rest["next_cursor"] is None


def test_lista_vacia(db_client: TestClient, ana: dict[str, str]) -> None:
    body = db_client.get(ALBUMS, headers=bearer(ana)).json()

    assert body == {"items": [], "next_cursor": None}


def test_edita_solo_lo_que_llega(db_client: TestClient, ana: dict[str, str]) -> None:
    album = _create(db_client, ana)

    response = db_client.patch(
        f"{ALBUMS}/{album['id']}",
        headers=bearer(ana),
        json={"custom_category": "Promo", "description": None},
    )

    assert response.status_code == 200
    body = response.json()
    assert (body["base_category"], body["custom_category"]) == (None, "Promo")
    assert body["description"] is None
    assert body["name"] == "Viaje a Cusco"
    updated = datetime.fromisoformat(body["updated_at"])
    assert updated > datetime.fromisoformat(album["updated_at"])


def test_editar_las_fechas_se_revisa_con_lo_guardado(
    db_client: TestClient, ana: dict[str, str]
) -> None:  # RN-25
    album = _create(db_client, ana)
    url = f"{ALBUMS}/{album['id']}"

    for fields in (
        {"date_start": "2026-08-01"},  # inicio después del fin guardado
        {"date_start": None},  # borra el inicio y deja el fin guardado
        {"date_end": "2026-07-19"},  # fin antes del inicio guardado
        {"date_start": "2026-07-20", "date_end": "2026-07-01"},  # los dos juntos
    ):
        response = db_client.patch(url, headers=bearer(ana), json=fields)
        assert response.status_code == 422, fields
        assert response.json()["code"] == "invalid_album_dates", fields

    cleared = db_client.patch(
        url, headers=bearer(ana), json={"date_start": None, "date_end": None}
    )

    assert cleared.status_code == 200
    assert (cleared.json()["date_start"], cleared.json()["date_end"]) == (None, None)


@pytest.mark.parametrize(
    "fields",
    [
        {"name": None},
        {"name": ""},
        {"base_category": None},
        {"base_category": "family", "custom_category": "Promo"},
        {"base_category": None, "custom_category": None},
        {"owner_id": str(uuid.uuid4())},
    ],
)
def test_editar_con_datos_invalidos_da_422(
    db_client: TestClient, ana: dict[str, str], fields: dict[str, Any]
) -> None:
    album = _create(db_client, ana)

    response = db_client.patch(
        f"{ALBUMS}/{album['id']}", headers=bearer(ana), json=fields
    )

    assert response.status_code == 422


def test_patch_vacio_no_cambia_nada(db_client: TestClient, ana: dict[str, str]) -> None:
    album = _create(db_client, ana)

    response = db_client.patch(f"{ALBUMS}/{album['id']}", headers=bearer(ana), json={})

    assert response.status_code == 200
    assert response.json() == album


def test_de_categoria_propia_a_base(db_client: TestClient, ana: dict[str, str]) -> None:
    album = _create(db_client, ana, base_category=None, custom_category="Promo")

    # La otra puede llegar en null: la que tiene valor reemplaza a la anterior.
    response = db_client.patch(
        f"{ALBUMS}/{album['id']}",
        headers=bearer(ana),
        json={"base_category": "family", "custom_category": None},
    )

    assert response.status_code == 200
    body = response.json()
    assert (body["base_category"], body["custom_category"]) == ("family", None)


@pytest.mark.parametrize(
    "params", [{"limit": 0}, {"limit": 101}, {"cursor": "no-es-un-uuid"}]
)
def test_parametros_de_la_lista_invalidos(
    db_client: TestClient, ana: dict[str, str], params: dict[str, Any]
) -> None:
    response = db_client.get(ALBUMS, headers=bearer(ana), params=params)

    assert response.status_code == 422


def test_renombrar_a_un_nombre_usado_da_409(
    db_client: TestClient, ana: dict[str, str]
) -> None:
    _create(db_client, ana, name="Lima")
    album = _create(db_client, ana)

    response = db_client.patch(
        f"{ALBUMS}/{album['id']}", headers=bearer(ana), json={"name": "lima"}
    )

    assert response.status_code == 409


def test_borrar_quita_el_album(
    db_client: TestClient, ana: dict[str, str], database_url: str
) -> None:  # RN-26
    album = _create(db_client, ana)

    response = db_client.delete(f"{ALBUMS}/{album['id']}", headers=bearer(ana))

    assert response.status_code == 204
    assert (
        db_client.get(f"{ALBUMS}/{album['id']}", headers=bearer(ana)).status_code == 404
    )
    engine = create_engine(database_url)
    with engine.connect() as connection:
        left = connection.scalar(
            text("SELECT count(*) FROM album WHERE id = :id"), {"id": album["id"]}
        )
    engine.dispose()
    assert left == 0


def test_otra_cuenta_no_ve_edita_ni_borra(
    db_client: TestClient, ana: dict[str, str], luis: dict[str, str]
) -> None:  # RNF-02, D60
    album = _create(db_client, ana)
    url = f"{ALBUMS}/{album['id']}"

    assert db_client.get(ALBUMS, headers=bearer(luis)).json()["items"] == []
    responses = [
        db_client.get(url, headers=bearer(luis)),
        db_client.patch(url, headers=bearer(luis), json={"name": "Mío"}),
        db_client.delete(url, headers=bearer(luis)),
    ]

    assert [r.status_code for r in responses] == [404, 404, 404]
    assert {r.json()["code"] for r in responses} == {"not_found"}
    # Igual que un álbum que no existe: no se revela nada.
    missing = db_client.get(f"{ALBUMS}/{uuid.uuid4()}", headers=bearer(luis))
    assert missing.json() == responses[0].json()
    assert db_client.get(url, headers=bearer(ana)).json()["name"] == "Viaje a Cusco"


def test_sin_sesion_da_401(db_client: TestClient) -> None:
    url = f"{ALBUMS}/{uuid.uuid4()}"
    responses = [
        db_client.post(ALBUMS, json=CUSCO),
        db_client.get(ALBUMS),
        db_client.get(url),
        db_client.patch(url, json={"name": "x"}),
        db_client.delete(url),
    ]

    assert [r.status_code for r in responses] == [401] * 5
