"""Miembros contra PostgreSQL con tres cuentas (A3b: HU-13 a HU-16; RN-27,
RN-69, RN-70, RN-78, D60, D93, D96, RNF-02)."""

import re
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import FakeEmailSender
from tests.modules.users.adapters.controllers.accounts import (
    bearer,
    register_and_log_in,
)

ALBUMS = "/api/v1/albums"
Tokens = dict[str, str]


@pytest.fixture
def ana(db_client: TestClient, outbox: FakeEmailSender) -> Tokens:
    return register_and_log_in(db_client, outbox, "ana.rios", "Ana")


@pytest.fixture
def luis(db_client: TestClient, outbox: FakeEmailSender) -> Tokens:
    return register_and_log_in(db_client, outbox, "luis.paz", "Luis")


@pytest.fixture
def maria(db_client: TestClient, outbox: FakeEmailSender) -> Tokens:
    return register_and_log_in(db_client, outbox, "maria.sol", "María")


@pytest.fixture
def album(db_client: TestClient, ana: Tokens) -> str:
    body = {"name": "Viaje a Cusco", "base_category": "travel"}
    response = db_client.post(ALBUMS, headers=bearer(ana), json=body)
    assert response.status_code == 201, response.text
    album_id: str = response.json()["id"]
    return album_id


def _join(
    api: TestClient,
    outbox: FakeEmailSender,
    owner: Tokens,
    album_id: str,
    who: tuple[Tokens, str],
    role: str,
) -> None:
    """El dueño invita y la cuenta acepta con el enlace del correo."""
    tokens, email = who
    invite = api.post(
        f"{ALBUMS}/{album_id}/invitations",
        headers=bearer(owner),
        json={"email": email, "role": role},
    )
    assert invite.status_code == 201, invite.text
    match = re.search(r"/invitations\?token=(\S+)", outbox.sent[-1].text)
    assert match
    accept = api.post(
        f"{ALBUMS}/invitations/accept",
        headers=bearer(tokens),
        json={"token": match.group(1)},
    )
    assert accept.status_code == 200, accept.text


@pytest.fixture
def shared(
    db_client: TestClient,
    outbox: FakeEmailSender,
    ana: Tokens,
    luis: Tokens,
    maria: Tokens,
    album: str,
) -> dict[str, str]:
    """Luis entra como editor y María como lectora; devuelve los user_id."""
    _join(db_client, outbox, ana, album, (luis, "luis.paz@correo.com"), "editor")
    _join(db_client, outbox, ana, album, (maria, "maria.sol@correo.com"), "viewer")
    members = _members(db_client, ana, album).json()["items"]
    return {m["username"]: m["user_id"] for m in members}


def _members(api: TestClient, tokens: Tokens, album_id: str) -> Any:
    return api.get(f"{ALBUMS}/{album_id}/members", headers=bearer(tokens))


def _set_role(
    api: TestClient, tokens: Tokens, album_id: str, user_id: str, role: str
) -> Any:
    return api.patch(
        f"{ALBUMS}/{album_id}/members/{user_id}",
        headers=bearer(tokens),
        json={"role": role},
    )


def _remove(api: TestClient, tokens: Tokens, album_id: str, user_id: str) -> Any:
    return api.delete(f"{ALBUMS}/{album_id}/members/{user_id}", headers=bearer(tokens))


def test_todos_ven_la_lista_sin_correos_con_el_dueno_primero(
    db_client: TestClient,
    ana: Tokens,
    luis: Tokens,
    maria: Tokens,
    album: str,
    shared: dict[str, str],
) -> None:
    for tokens in (ana, luis, maria):
        response = _members(db_client, tokens, album)
        assert response.status_code == 200
        items = response.json()["items"]
        assert [(m["username"], m["role"]) for m in items] == [
            ("ana.rios", "owner"),
            ("luis.paz", "editor"),
            ("maria.sol", "viewer"),
        ]
        assert all("email" not in m for m in items)  # RN-78
    # HU-13: la lista de Luis trae al dueño para "COMPARTIDOS CONMIGO".
    [listed] = db_client.get(ALBUMS, headers=bearer(luis)).json()["items"]
    assert listed["owner"] == {
        "first_name": "Ana",
        "paternal_surname": "Ríos",
        "username": "ana.rios",
    }


def test_un_editor_no_cambia_roles_ni_saca(
    db_client: TestClient, luis: Tokens, album: str, shared: dict[str, str]
) -> None:
    maria_id = shared["maria.sol"]
    for response in (
        _set_role(db_client, luis, album, maria_id, "editor"),
        _remove(db_client, luis, album, maria_id),
    ):
        assert response.status_code == 403
        assert response.json()["code"] == "album_permission_denied"


def test_el_dueno_pasa_al_editor_a_lector_y_ya_no_etiqueta(
    db_client: TestClient,
    ana: Tokens,
    luis: Tokens,
    album: str,
    shared: dict[str, str],
) -> None:
    response = _set_role(db_client, ana, album, shared["luis.paz"], "viewer")

    assert response.status_code == 200
    assert (response.json()["username"], response.json()["role"]) == (
        "luis.paz",
        "viewer",
    )
    tag = db_client.post(
        f"{ALBUMS}/{album}/tags", headers=bearer(luis), json={"name": "cusco"}
    )
    assert tag.status_code == 403  # RN-05: el lector solo ve


def test_errores_al_cambiar_el_rol(
    db_client: TestClient, ana: Tokens, album: str, shared: dict[str, str]
) -> None:
    own = _set_role(db_client, ana, album, shared["ana.rios"], "editor")
    assert (own.status_code, own.json()["code"]) == (422, "owner_role_fixed")
    owner_role = _set_role(db_client, ana, album, shared["luis.paz"], "owner")
    assert owner_role.status_code == 422
    assert owner_role.json()["code"] == "validation_error"
    stranger = _set_role(db_client, ana, album, str(uuid.uuid4()), "viewer")
    assert (stranger.status_code, stranger.json()["code"]) == (
        404,
        "member_not_found",
    )


def test_el_dueno_saca_a_la_lectora_y_pierde_todo_acceso(
    db_client: TestClient,
    ana: Tokens,
    maria: Tokens,
    album: str,
    shared: dict[str, str],
) -> None:
    assert _remove(db_client, ana, album, shared["maria.sol"]).status_code == 204

    # RN-27: ya no lo ve ni lo abre (404, D60).
    opened = db_client.get(f"{ALBUMS}/{album}", headers=bearer(maria))
    assert opened.status_code == 404
    assert db_client.get(ALBUMS, headers=bearer(maria)).json()["items"] == []
    assert _members(db_client, maria, album).status_code == 404
    # Sacarla otra vez da lo mismo.
    assert _remove(db_client, ana, album, shared["maria.sol"]).status_code == 204


def test_el_editor_sale_y_el_dueno_recibe_un_correo(
    db_client: TestClient,
    outbox: FakeEmailSender,
    ana: Tokens,
    luis: Tokens,
    album: str,
    shared: dict[str, str],
) -> None:
    leave = db_client.delete(f"{ALBUMS}/{album}/members/me", headers=bearer(luis))

    assert leave.status_code == 204
    assert outbox.sent[-1].to == "ana.rios@correo.com"
    assert outbox.sent[-1].subject == "Luis Ríos salió de tu álbum"
    names = [m["username"] for m in _members(db_client, ana, album).json()["items"]]
    assert names == ["ana.rios", "maria.sol"]
    again = db_client.delete(f"{ALBUMS}/{album}/members/me", headers=bearer(luis))
    assert again.status_code == 404


def test_el_dueno_no_sale_ni_se_saca(
    db_client: TestClient, ana: Tokens, album: str, shared: dict[str, str]
) -> None:
    leave = db_client.delete(f"{ALBUMS}/{album}/members/me", headers=bearer(ana))
    remove = _remove(db_client, ana, album, shared["ana.rios"])
    for response in (leave, remove):
        assert (response.status_code, response.json()["code"]) == (
            422,
            "owner_cannot_leave",
        )


def test_otra_cuenta_recibe_404_y_sin_sesion_401(
    db_client: TestClient, maria: Tokens, album: str
) -> None:
    # RNF-02: María no es miembro; el álbum no existe para ella (D60).
    ana_id = str(uuid.uuid4())  # da igual quién: el álbum se revisa primero
    calls = [
        ("GET", f"{ALBUMS}/{album}/members", None),
        ("PATCH", f"{ALBUMS}/{album}/members/{ana_id}", {"role": "viewer"}),
        ("DELETE", f"{ALBUMS}/{album}/members/{ana_id}", None),
        ("DELETE", f"{ALBUMS}/{album}/members/me", None),
    ]
    for method, url, body in calls:
        other = db_client.request(method, url, headers=bearer(maria), json=body)
        assert (other.status_code, other.json()["code"]) == (404, "not_found"), url
        anonymous = db_client.request(method, url, json=body)
        assert anonymous.status_code == 401, url
