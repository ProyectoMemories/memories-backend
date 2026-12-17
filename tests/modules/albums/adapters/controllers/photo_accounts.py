"""Escena de A4a por HTTP: un álbum de Ana con Luis (editor) y María (lectora),
y Pedro, que no es miembro (RNF-02)."""

from dataclasses import dataclass
from typing import Any

from fastapi.testclient import TestClient

from app.modules.albums.adapters.services.pillow_photo_inspector import (
    PillowPhotoInspector,
)
from tests.modules.albums.adapters.controllers.album_accounts import ALBUMS, Tokens
from tests.modules.albums.adapters.services.images import image_bytes
from tests.modules.users.adapters.controllers.accounts import bearer

JPEG = image_bytes("JPEG", (960, 720))
PNG = image_bytes("PNG", (40, 30))
# Lo que se guarda: la misma imagen sin datos de la cámara (RN-86).
STORED_JPEG = PillowPhotoInspector().clean(JPEG)
STORED_PNG = PillowPhotoInspector().clean(PNG)


@dataclass
class PhotoScene:
    api: TestClient
    album: str
    ana: Tokens
    luis: Tokens
    maria: Tokens
    pedro: Tokens

    @property
    def photos(self) -> str:
        return f"{ALBUMS}/{self.album}/photos"

    @property
    def cover(self) -> str:
        return f"{ALBUMS}/{self.album}/cover"

    def upload(
        self,
        tokens: Tokens,
        data: bytes = JPEG,
        date: dict[str, str] | None = None,
        album: str | None = None,
    ) -> Any:
        url = f"{ALBUMS}/{album}/photos" if album else self.photos
        return self.api.post(
            url,
            headers=bearer(tokens),
            files={"file": ("foto.jpg", data, "image/jpeg")},
            data=date or {"year": "2025", "month": "3"},
        )

    def uploaded(self, tokens: Tokens, data: bytes = JPEG) -> str:
        response = self.upload(tokens, data)
        assert response.status_code == 201, response.text
        photo_id: str = response.json()["id"]
        return photo_id

    def new_album(self, tokens: Tokens, name: str) -> str:
        body = {"name": name, "base_category": "travel"}
        response = self.api.post(ALBUMS, headers=bearer(tokens), json=body)
        assert response.status_code == 201, response.text
        album_id: str = response.json()["id"]
        return album_id
