"""/api/v1/admin/accounts contra PostgreSQL (HU-07 y HU-08 de users, U5b).

RN-02, RN-16, RN-17, D60, D91 y RNF-02 (quien no es superusuario no entra).
"""

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlalchemy import create_engine, text

from tests.conftest import FakeEmailSender
from tests.modules.users.adapters.controllers.accounts import (
    PASSWORD,
    bearer,
    register_and_log_in,
)

ACCOUNTS = "/api/v1/admin/accounts"
ME = "/api/v1/users/me"


def _make_superuser(database_url: str, username: str) -> None:
    # Así lo deja superusers.json (D90); la API no tiene ruta para darlo (D28).
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE app_user SET is_superuser = true WHERE username = :u"),
            {"u": username},
        )
    engine.dispose()


@pytest.fixture
def admin(
    db_client: TestClient, outbox: FakeEmailSender, database_url: str
) -> dict[str, str]:
    tokens = register_and_log_in(db_client, outbox, "vic.admin", "Vic")
    _make_superuser(database_url, "vic.admin")
    return tokens


def _account_id(api: TestClient, tokens: dict[str, str]) -> str:
    account_id: str = api.get(ME, headers=bearer(tokens)).json()["id"]
    return account_id


def _post(
    api: TestClient, tokens: dict[str, str], account_id: str, action: str
) -> Response:
    return api.post(f"{ACCOUNTS}/{account_id}/{action}", headers=bearer(tokens))


def test_quien_no_es_superusuario_recibe_404_en_todo(
    db_client: TestClient, outbox: FakeEmailSender, admin: dict[str, str]
) -> None:  # D91, RNF-02
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    admin_id = _account_id(db_client, admin)

    responses = [
        db_client.get(ACCOUNTS, headers=bearer(ana)),
        _post(db_client, ana, admin_id, "suspend"),
        _post(db_client, ana, admin_id, "unsuspend"),
        # Aun con un id mal escrito: no se revela que la ruta existe.
        _post(db_client, ana, "no-es-un-id", "suspend"),
        _post(db_client, ana, "no-es-un-id", "unsuspend"),
    ]

    assert [(r.status_code, r.json()["code"]) for r in responses] == [
        (404, "not_found")
    ] * 5


def test_sin_sesion_responde_401(db_client: TestClient) -> None:
    response = db_client.get(ACCOUNTS)

    assert (response.status_code, response.json()["code"]) == (
        401,
        "not_authenticated",
    )


def test_lista_las_cuentas_por_paginas_y_sin_contenido(
    db_client: TestClient, outbox: FakeEmailSender, admin: dict[str, str]
) -> None:  # RN-02
    register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    register_and_log_in(db_client, outbox, "luis.paz", "Luis")

    first = db_client.get(ACCOUNTS, headers=bearer(admin), params={"limit": 2}).json()
    second = db_client.get(
        ACCOUNTS,
        headers=bearer(admin),
        params={"limit": 2, "cursor": first["next_cursor"]},
    ).json()

    usernames = [a["username"] for a in first["items"] + second["items"]]
    assert usernames == ["luis.paz", "ana.rios", "vic.admin"]
    assert second["next_cursor"] is None
    assert set(first["items"][0]) == {
        "id",
        "username",
        "email",
        "first_name",
        "paternal_surname",
        "maternal_surname",
        "status",
        "is_superuser",
        "created_at",
    }
    assert second["items"][-1]["is_superuser"] is True


def test_busca_por_el_comienzo_del_usuario_o_del_correo(
    db_client: TestClient, outbox: FakeEmailSender, admin: dict[str, str]
) -> None:
    register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    register_and_log_in(db_client, outbox, "luis.paz", "Luis")

    def search(q: str) -> list[str]:
        body = db_client.get(ACCOUNTS, headers=bearer(admin), params={"q": q}).json()
        return [a["username"] for a in body["items"]]

    assert search("AN") == ["ana.rios"]
    assert search("luis.paz@correo") == ["luis.paz"]
    assert search("%") == []


def test_filtra_por_estado_y_superusuario(
    db_client: TestClient, outbox: FakeEmailSender, admin: dict[str, str]
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    register_and_log_in(db_client, outbox, "luis.paz", "Luis")
    assert (
        _post(db_client, admin, _account_id(db_client, ana), "suspend").status_code
        == 204
    )

    def names(**params: str) -> list[str]:
        body = db_client.get(ACCOUNTS, headers=bearer(admin), params=params).json()
        return [a["username"] for a in body["items"]]

    assert names(status="suspended") == ["ana.rios"]
    assert names(status="active", superuser="false") == ["luis.paz"]
    assert names(superuser="true") == ["vic.admin"]
    bad = db_client.get(ACCOUNTS, headers=bearer(admin), params={"status": "otro"})
    assert bad.status_code == 422


def test_suspende_corta_la_sesion_avisa_y_no_deja_entrar(
    db_client: TestClient, outbox: FakeEmailSender, admin: dict[str, str]
) -> None:  # RN-16, RN-17
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    ana_id = _account_id(db_client, ana)

    assert _post(db_client, admin, ana_id, "suspend").status_code == 204

    assert db_client.get(ME, headers=bearer(ana)).status_code == 401
    refresh = db_client.post(
        "/api/v1/auth/refresh", json={"refresh_token": ana["refresh_token"]}
    )
    assert refresh.status_code == 401
    login = db_client.post(
        "/api/v1/auth/login",
        json={"identifier": "ana.rios", "password": PASSWORD, "platform": "android"},
    )
    assert (login.status_code, login.json()["code"]) == (403, "account_suspended")
    assert outbox.sent[-1].subject == "Tu cuenta de Memories fue suspendida"
    assert outbox.sent[-1].to == "ana.rios@correo.com"


def test_suspender_dos_veces_y_levantar_la_suspension(
    db_client: TestClient, outbox: FakeEmailSender, admin: dict[str, str]
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    ana_id = _account_id(db_client, ana)
    sent_before = len(outbox.sent)

    assert _post(db_client, admin, ana_id, "suspend").status_code == 204
    assert _post(db_client, admin, ana_id, "suspend").status_code == 204
    assert _post(db_client, admin, ana_id, "unsuspend").status_code == 204
    assert _post(db_client, admin, ana_id, "unsuspend").status_code == 204

    assert len(outbox.sent) == sent_before + 1  # sin correo al levantarla
    login = db_client.post(
        "/api/v1/auth/login",
        json={"identifier": "ana.rios", "password": PASSWORD, "platform": "android"},
    )
    assert login.status_code == 200


def test_suspende_y_levanta_una_cuenta_sin_verificar(
    db_client: TestClient, outbox: FakeEmailSender, admin: dict[str, str]
) -> None:  # D92: antes daba 500 por ck_app_user_verified
    data = {
        "username": "eva.sin.verificar",
        "email": "eva@correo.com",
        "password": PASSWORD,
        "first_name": "Eva",
        "paternal_surname": "Paz",
        "birth_date": "2000-05-17",
        "accepts_privacy_policy": True,
    }
    assert db_client.post("/api/v1/auth/register", json=data).status_code == 201
    accounts = db_client.get(
        ACCOUNTS, headers=bearer(admin), params={"q": "eva"}
    ).json()["items"]
    [eva] = accounts
    assert eva["status"] == "unverified"

    assert _post(db_client, admin, eva["id"], "suspend").status_code == 204
    suspended = db_client.get(
        ACCOUNTS, headers=bearer(admin), params={"q": "eva"}
    ).json()["items"][0]
    assert suspended["status"] == "suspended"
    # Su correo no está verificado: no se le avisa (D92).
    assert all(
        mail.subject != "Tu cuenta de Memories fue suspendida" for mail in outbox.sent
    )

    assert _post(db_client, admin, eva["id"], "unsuspend").status_code == 204
    lifted = db_client.get(ACCOUNTS, headers=bearer(admin), params={"q": "eva"}).json()[
        "items"
    ][0]
    assert lifted["status"] == "unverified"


def test_no_suspende_a_un_superusuario(
    db_client: TestClient, admin: dict[str, str]
) -> None:
    response = _post(db_client, admin, _account_id(db_client, admin), "suspend")

    assert (response.status_code, response.json()["code"]) == (
        409,
        "cannot_suspend_superuser",
    )


def test_no_suspende_una_cuenta_pendiente_de_eliminacion(
    db_client: TestClient, outbox: FakeEmailSender, admin: dict[str, str]
) -> None:
    ana = register_and_log_in(db_client, outbox, "ana.rios", "Ana")
    ana_id = _account_id(db_client, ana)
    delete = db_client.post(
        "/api/v1/auth/account/delete",
        headers=bearer(ana),
        json={"current_password": PASSWORD},
    )
    assert delete.status_code == 204

    response = _post(db_client, admin, ana_id, "suspend")

    assert (response.status_code, response.json()["code"]) == (
        409,
        "account_pending_deletion",
    )


def test_cuenta_que_no_existe(db_client: TestClient, admin: dict[str, str]) -> None:
    response = _post(
        db_client, admin, "0192f0c4-0000-7000-8000-000000000000", "suspend"
    )

    assert (response.status_code, response.json()["code"]) == (404, "not_found")


def test_me_dice_si_soy_superusuario(
    db_client: TestClient, admin: dict[str, str]
) -> None:
    assert db_client.get(ME, headers=bearer(admin)).json()["is_superuser"] is True
    edited = db_client.patch(ME, headers=bearer(admin), json={"first_name": "Victor"})
    assert edited.json()["is_superuser"] is True
