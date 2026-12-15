"""Cuentas que entran a un álbum por invitación, para las pruebas de la API."""

import re

from fastapi.testclient import TestClient

from tests.conftest import FakeEmailSender
from tests.modules.users.adapters.controllers.accounts import bearer

ALBUMS = "/api/v1/albums"
Tokens = dict[str, str]


def join_album(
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
