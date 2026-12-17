"""Portada por HTTP contra PostgreSQL con cuatro cuentas (A4a: HU-20; RN-05,
RN-23, RN-24, D60, D93, D98 P3, RNF-02)."""

from typing import Any

from tests.modules.albums.adapters.controllers.album_accounts import ALBUMS
from tests.modules.albums.adapters.controllers.photo_accounts import (
    JPEG,
    PNG,
    STORED_JPEG,
    PhotoScene,
)
from tests.modules.albums.use_cases.photo_fakes import FakePhotoStorage
from tests.modules.users.adapters.controllers.accounts import bearer


def _set(scene: PhotoScene, tokens: dict[str, str], photo: str) -> int:
    body = {"photo_id": photo}
    return scene.api.put(scene.cover, headers=bearer(tokens), json=body).status_code


def _upload(scene: PhotoScene, tokens: dict[str, str], data: bytes = PNG) -> Any:
    return scene.api.put(
        f"{scene.cover}/upload",
        headers=bearer(tokens),
        files={"file": ("portada.png", data, "image/png")},
    )


def test_el_dueno_elige_una_foto_y_todos_la_ven(scene: PhotoScene) -> None:
    photo = scene.uploaded(scene.luis)

    response = scene.api.put(
        scene.cover, headers=bearer(scene.ana), json={"photo_id": photo}
    )

    assert response.status_code == 200, response.text
    assert (response.json()["cover"], response.json()["cover_photo_id"]) == (
        "photo",
        photo,
    )
    for tokens in (scene.ana, scene.luis, scene.maria):
        cover = scene.api.get(scene.cover, headers=bearer(tokens))
        assert cover.status_code == 200
        assert cover.content == STORED_JPEG
    [listed] = scene.api.get(ALBUMS, headers=bearer(scene.maria)).json()["items"]
    assert listed["cover"] == "photo"


def test_solo_el_dueno_cambia_la_portada(scene: PhotoScene) -> None:
    photo = scene.uploaded(scene.luis)

    assert _set(scene, scene.luis, photo) == 403
    assert _set(scene, scene.maria, photo) == 403
    assert _set(scene, scene.pedro, photo) == 404
    assert _upload(scene, scene.luis).status_code == 403
    removed = scene.api.delete(scene.cover, headers=bearer(scene.luis))
    assert removed.status_code == 403
    assert scene.api.get(scene.cover, headers=bearer(scene.pedro)).status_code == 404


def test_una_foto_de_otro_album_no_sirve_de_portada(scene: PhotoScene) -> None:
    other = scene.new_album(scene.ana, "Otro")
    response = scene.upload(scene.ana, album=other)
    assert response.status_code == 201

    assert _set(scene, scene.ana, response.json()["id"]) == 404


def test_borrar_la_foto_de_portada_deja_el_album_sin_portada(
    scene: PhotoScene,
) -> None:
    photo = scene.uploaded(scene.ana)
    assert _set(scene, scene.ana, photo) == 200

    url = f"{scene.photos}/{photo}"
    assert scene.api.delete(url, headers=bearer(scene.ana)).status_code == 204

    album = scene.api.get(f"{ALBUMS}/{scene.album}", headers=bearer(scene.ana))
    assert album.json()["cover"] is None
    assert scene.api.get(scene.cover, headers=bearer(scene.ana)).status_code == 404


def test_subir_una_portada_reemplaza_la_anterior_y_quitarla_la_borra(
    scene: PhotoScene, photo_storage: FakePhotoStorage
) -> None:
    first = _upload(scene, scene.ana)
    assert first.status_code == 200, first.text
    assert first.json()["cover"] == "upload"
    assert len(photo_storage.files) == 1

    second = _upload(scene, scene.ana, JPEG)
    assert second.status_code == 200
    assert len(photo_storage.files) == 1  # la anterior se borró (D97)
    cover = scene.api.get(scene.cover, headers=bearer(scene.maria))
    assert cover.content == STORED_JPEG

    removed = scene.api.delete(scene.cover, headers=bearer(scene.ana))
    assert removed.status_code == 204
    assert photo_storage.files == {}
    assert scene.api.get(scene.cover, headers=bearer(scene.ana)).status_code == 404


def test_una_portada_que_no_es_imagen_se_rechaza(
    scene: PhotoScene, photo_storage: FakePhotoStorage
) -> None:
    response = _upload(scene, scene.ana, b"no soy una imagen")

    assert response.status_code == 422
    assert photo_storage.files == {}
