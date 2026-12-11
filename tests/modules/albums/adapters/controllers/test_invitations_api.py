"""Invitaciones contra PostgreSQL con tres cuentas (A3: HU-10 a HU-12; RN-28,
RN-76 a RN-80, D60, D93, D96, RNF-02)."""

import re
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import FakeEmailSender
from tests.modules.users.adapters.controllers.accounts import (
    bearer,
    register_and_log_in,
)

ALBUMS = "/api/v1/albums"
CUSCO = {"name": "Viaje a Cusco", "base_category": "travel"}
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
    response = db_client.post(ALBUMS, headers=bearer(ana), json=CUSCO)
    assert response.status_code == 201, response.text
    album_id: str = response.json()["id"]
    return album_id


def _invite(
    api: TestClient, tokens: Tokens, album_id: str, email: str, role: str = "editor"
) -> Any:
    return api.post(
        f"{ALBUMS}/{album_id}/invitations",
        headers=bearer(tokens),
        json={"email": email, "role": role},
    )


def _link_token(outbox: FakeEmailSender) -> str:
    match = re.search(r"/invitations\?token=(\S+)", outbox.sent[-1].text)
    assert match, "el correo no trae el enlace"
    return match.group(1)


def _pending(api: TestClient, tokens: Tokens, album_id: str) -> Any:
    return api.get(f"{ALBUMS}/{album_id}/invitations", headers=bearer(tokens))


def _post_token(api: TestClient, tokens: Tokens, action: str, token: str) -> Any:
    return api.post(
        f"{ALBUMS}/invitations/{action}", headers=bearer(tokens), json={"token": token}
    )


def test_invitar_ver_y_aceptar_de_punta_a_punta(
    db_client: TestClient,
    outbox: FakeEmailSender,
    ana: Tokens,
    luis: Tokens,
    album: str,
) -> None:
    response = _invite(db_client, ana, album, "Luis.Paz@correo.com")
    assert response.status_code == 201, response.text
    body = response.json()
    assert (body["email"], body["role"]) == ("luis.paz@correo.com", "editor")
    assert outbox.sent[-1].to == "luis.paz@correo.com"
    token = _link_token(outbox)

    preview = _post_token(db_client, luis, "preview", token)
    assert preview.status_code == 200
    assert preview.json()["album_name"] == "Viaje a Cusco"
    assert preview.json()["invited_by"] == {
        "first_name": "Ana",
        "paternal_surname": "Ríos",
        "username": "ana.rios",
    }
    assert "email" not in preview.json()["invited_by"]  # RN-78

    joined = _post_token(db_client, luis, "accept", token)
    assert joined.json() == {"album_id": album, "role": "editor"}
    # D96 (P8): el dueño se entera.
    assert outbox.sent[-1].to == "ana.rios@correo.com"
    assert "Luis Ríos aceptó tu invitación" in outbox.sent[-1].subject
    # El álbum aparece en su lista y lo puede abrir y etiquetar (editor).
    [listed] = db_client.get(ALBUMS, headers=bearer(luis)).json()["items"]
    assert (listed["id"], listed["role"]) == (album, "editor")
    tag = db_client.post(
        f"{ALBUMS}/{album}/tags", headers=bearer(luis), json={"name": "cusco"}
    )
    assert tag.status_code == 200
    # Ya no está pendiente y el enlace no sirve otra vez.
    assert _pending(db_client, ana, album).json() == {"items": []}
    again = _post_token(db_client, luis, "accept", token)
    assert again.status_code == 404
    assert again.json()["code"] == "invitation_not_found"


def test_la_respuesta_es_igual_con_o_sin_cuenta(
    db_client: TestClient, outbox: FakeEmailSender, ana: Tokens, album: str
) -> None:
    # D96 (P5): nadie averigua qué correos están registrados.
    with_account = _invite(db_client, ana, album, "luis.paz@correo.com")
    without = _invite(db_client, ana, album, "nadie@correo.com")
    assert with_account.status_code == without.status_code == 201
    assert with_account.json().keys() == without.json().keys()
    assert (without.json()["email"], without.json()["role"]) == (
        "nadie@correo.com",
        "editor",
    )
    assert [email.to for email in outbox.sent[-2:]] == [
        "luis.paz@correo.com",
        "nadie@correo.com",
    ]


def test_otra_cuenta_con_el_enlace_recibe_403_y_sigue_pendiente(
    db_client: TestClient,
    outbox: FakeEmailSender,
    ana: Tokens,
    maria: Tokens,
    album: str,
) -> None:
    # RN-76: un enlace reenviado no sirve.
    _invite(db_client, ana, album, "luis.paz@correo.com")
    token = _link_token(outbox)

    for action in ("preview", "accept"):
        response = _post_token(db_client, maria, action, token)
        assert response.status_code == 403
        assert response.json()["code"] == "invitation_for_another_account"
    assert len(_pending(db_client, ana, album).json()["items"]) == 1
    assert db_client.get(f"{ALBUMS}/{album}", headers=bearer(maria)).status_code == 404


def test_un_editor_no_invita_ni_ve_las_invitaciones_y_otra_cuenta_no_ve_nada(
    db_client: TestClient,
    outbox: FakeEmailSender,
    ana: Tokens,
    luis: Tokens,
    maria: Tokens,
    album: str,
) -> None:
    _invite(db_client, ana, album, "luis.paz@correo.com")
    _post_token(db_client, luis, "accept", _link_token(outbox))

    assert _invite(db_client, luis, album, "x@correo.com").status_code == 403
    assert _pending(db_client, luis, album).status_code == 403
    assert _invite(db_client, maria, album, "x@correo.com").status_code == 404
    assert _pending(db_client, maria, album).status_code == 404


def test_errores_al_invitar(
    db_client: TestClient,
    outbox: FakeEmailSender,
    ana: Tokens,
    luis: Tokens,
    album: str,
) -> None:
    _invite(db_client, ana, album, "luis.paz@correo.com")
    _post_token(db_client, luis, "accept", _link_token(outbox))

    member = _invite(db_client, ana, album, "LUIS.paz@correo.com")
    assert (member.status_code, member.json()["code"]) == (409, "already_member")
    myself = _invite(db_client, ana, album, "ana.rios@correo.com")
    assert (myself.status_code, myself.json()["code"]) == (
        422,
        "cannot_invite_yourself",
    )
    owner = _invite(db_client, ana, album, "x@correo.com", role="owner")
    assert (owner.status_code, owner.json()["code"]) == (422, "validation_error")
    bad = _invite(db_client, ana, album, "no-es-correo")
    assert bad.status_code == 422


def test_anular_deja_el_enlace_sin_servir(
    db_client: TestClient,
    outbox: FakeEmailSender,
    ana: Tokens,
    luis: Tokens,
    album: str,
) -> None:
    created = _invite(db_client, ana, album, "luis.paz@correo.com").json()
    token = _link_token(outbox)
    url = f"{ALBUMS}/{album}/invitations/{created['id']}"

    assert db_client.delete(url, headers=bearer(ana)).status_code == 204
    assert db_client.delete(url, headers=bearer(ana)).status_code == 204
    assert _post_token(db_client, luis, "preview", token).status_code == 404


def test_reinvitar_anula_el_enlace_anterior(
    db_client: TestClient,
    outbox: FakeEmailSender,
    ana: Tokens,
    luis: Tokens,
    album: str,
) -> None:
    # RN-77.
    _invite(db_client, ana, album, "luis.paz@correo.com", "editor")
    old = _link_token(outbox)
    _invite(db_client, ana, album, "luis.paz@correo.com", "viewer")
    new = _link_token(outbox)

    assert _post_token(db_client, luis, "preview", old).status_code == 404
    joined = _post_token(db_client, luis, "accept", new)
    assert joined.json()["role"] == "viewer"


def test_hasta_10_personas_por_album(
    db_client: TestClient, ana: Tokens, album: str
) -> None:
    # RN-80: Ana + 9 pendientes = 10.
    for n in range(9):
        assert _invite(db_client, ana, album, f"p{n}@correo.com").status_code == 201
    full = _invite(db_client, ana, album, "otra@correo.com")
    assert (full.status_code, full.json()["code"]) == (422, "album_full")


def test_con_el_album_lleno_se_puede_reinvitar_a_una_pendiente(
    db_client: TestClient, ana: Tokens, album: str
) -> None:
    # RN-77 y RN-80: la nueva reemplaza a la anterior, no suma una persona.
    # Diez llamadas en total, justo el límite por minuto.
    for n in range(9):
        assert _invite(db_client, ana, album, f"p{n}@correo.com").status_code == 201
    again = _invite(db_client, ana, album, "p0@correo.com", "viewer")
    assert again.status_code == 201, again.text


def test_anular_una_invitacion_de_otro_album_da_404(
    db_client: TestClient, ana: Tokens, album: str
) -> None:
    created = _invite(db_client, ana, album, "luis.paz@correo.com").json()
    lima = {"name": "Lima", "base_category": "travel"}
    other = db_client.post(ALBUMS, headers=bearer(ana), json=lima).json()["id"]

    url = f"{ALBUMS}/{other}/invitations/{created['id']}"
    response = db_client.delete(url, headers=bearer(ana))
    assert (response.status_code, response.json()["code"]) == (
        404,
        "invitation_not_found",
    )
    assert len(_pending(db_client, ana, album).json()["items"]) == 1


def test_mas_de_10_invitaciones_por_minuto_da_429(
    db_client: TestClient, ana: Tokens, album: str
) -> None:
    # D96 (P5): por cuenta. Reinvitar al mismo correo también cuenta.
    for _ in range(10):
        assert _invite(db_client, ana, album, "luis@correo.com").status_code == 201
    response = _invite(db_client, ana, album, "luis@correo.com")
    assert response.status_code == 429
    assert "retry-after" in response.headers


def test_sin_sesion_401(db_client: TestClient, album: str) -> None:
    assert (
        db_client.post(f"{ALBUMS}/invitations/preview", json={"token": "x"}).status_code
        == 401
    )
