"""Fixtures de las pruebas de la API de memories: el mismo álbum de albums."""

import pytest
from fastapi.testclient import TestClient

from tests.conftest import FakeEmailSender
from tests.modules.albums.adapters.controllers.album_accounts import (
    Tokens,
    join_album,
)
from tests.modules.albums.adapters.controllers.photo_accounts import PhotoScene
from tests.modules.users.adapters.controllers.accounts import register_and_log_in


@pytest.fixture
def scene(db_client: TestClient, outbox: FakeEmailSender) -> PhotoScene:
    """Ana es la dueña, Luis editor, María lectora y Pedro no es miembro."""

    def account(username: str, name: str) -> Tokens:
        return register_and_log_in(db_client, outbox, username, name)

    ana, luis = account("ana.rios", "Ana"), account("luis.paz", "Luis")
    maria, pedro = account("maria.sol", "María"), account("pedro.gil", "Pedro")
    scene = PhotoScene(db_client, "", ana, luis, maria, pedro)
    scene.album = scene.new_album(ana, "Viaje a Cusco")
    join = (db_client, outbox, ana, scene.album)
    join_album(*join, (luis, "luis.paz@correo.com"), "editor")
    join_album(*join, (maria, "maria.sol@correo.com"), "viewer")
    return scene
