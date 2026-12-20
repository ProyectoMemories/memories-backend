"""El orden de las fotos por HTTP contra PostgreSQL (A4e: HU-30 a HU-33; RN-87,
RN-88, D60, D93, D103, RNF-02). Ana es dueña, Luis editor, María lectora y
Pedro no es miembro."""

import uuid
from typing import Any

import pytest

from app.modules.albums.adapters.controllers import photo_requests
from app.modules.albums.use_cases import album_photos
from tests.modules.albums.adapters.controllers.album_accounts import ALBUMS, Tokens
from tests.modules.albums.adapters.controllers.photo_accounts import PNG, PhotoScene
from tests.modules.users.adapters.controllers.accounts import bearer


def _arrange(scene: PhotoScene, tokens: Tokens, ids: list[str]) -> Any:
    return scene.api.put(
        f"{scene.photos}/order", headers=bearer(tokens), json={"photo_ids": ids}
    )


def _set_order(scene: PhotoScene, tokens: Tokens, order: str | None) -> Any:
    return scene.api.patch(
        f"{ALBUMS}/{scene.album}", headers=bearer(tokens), json={"photo_order": order}
    )


def _list(scene: PhotoScene, tokens: Tokens, cursor: str | None = None) -> Any:
    params = {"cursor": cursor} if cursor else {}
    return scene.api.get(scene.photos, headers=bearer(tokens), params=params)


def _ids(scene: PhotoScene, tokens: Tokens) -> list[str]:
    return [item["id"] for item in _list(scene, tokens).json()["items"]]


def _three(scene: PhotoScene) -> list[str]:
    return [scene.uploaded(scene.ana, PNG) for _ in range(3)]


def test_el_dueno_elige_el_modo_y_todos_ven_ese_orden(scene: PhotoScene) -> None:
    older = scene.upload(scene.ana, PNG, {"year": "2020"}).json()["id"]
    newer = scene.upload(scene.luis, PNG, {"year": "2024"}).json()["id"]
    album = scene.api.get(f"{ALBUMS}/{scene.album}", headers=bearer(scene.maria))
    assert album.json()["photo_order"] == "taken_desc"
    assert _ids(scene, scene.maria) == [newer, older]

    response = _set_order(scene, scene.ana, "taken_asc")

    assert response.status_code == 200, response.text
    assert response.json()["photo_order"] == "taken_asc"
    for tokens in (scene.ana, scene.luis, scene.maria):
        assert _ids(scene, tokens) == [older, newer]


def test_solo_el_dueno_cambia_el_modo_y_debe_ser_uno_de_los_cuatro(
    scene: PhotoScene,
) -> None:
    for tokens in (scene.luis, scene.maria):
        denied = _set_order(scene, tokens, "custom")
        assert (denied.status_code, denied.json()["code"]) == (
            403,
            "album_permission_denied",
        )
    assert _set_order(scene, scene.pedro, "custom").status_code == 404
    assert _set_order(scene, scene.ana, "al_azar").status_code == 422
    assert _set_order(scene, scene.ana, None).status_code == 422


def test_el_dueno_ordena_a_mano_y_luego_el_editor(scene: PhotoScene) -> None:
    a, b, c = _three(scene)
    early = _arrange(scene, scene.luis, [b, a, c])
    assert (early.status_code, early.json()["code"]) == (403, "album_permission_denied")

    assert _arrange(scene, scene.ana, [b, c, a]).status_code == 204
    album = scene.api.get(f"{ALBUMS}/{scene.album}", headers=bearer(scene.luis))
    assert album.json()["photo_order"] == "custom"
    assert _ids(scene, scene.maria) == [b, c, a]

    assert _arrange(scene, scene.luis, [a, b, c]).status_code == 204
    new = scene.uploaded(scene.luis, PNG)
    assert _ids(scene, scene.maria) == [a, b, c, new]


def test_el_lector_no_ordena_un_ajeno_recibe_404_y_sin_sesion_401(
    scene: PhotoScene,
) -> None:
    ids = _three(scene)
    _set_order(scene, scene.ana, "custom")

    assert _arrange(scene, scene.maria, ids[::-1]).status_code == 403
    assert _arrange(scene, scene.pedro, ids[::-1]).status_code == 404
    anonymous = scene.api.put(f"{scene.photos}/order", json={"photo_ids": ids})
    assert anonymous.status_code == 401
    assert _ids(scene, scene.ana) == ids


def test_si_las_fotos_cambiaron_409_y_con_repetidas_422(scene: PhotoScene) -> None:
    a, b, c = _three(scene)

    missing = _arrange(scene, scene.ana, [a, b])
    alien = _arrange(scene, scene.ana, [a, b, c, str(uuid.uuid4())])
    repeated = _arrange(scene, scene.ana, [a, b, c, a])

    for response in (missing, alien):
        assert (response.status_code, response.json()["code"]) == (
            409,
            "photo_order_outdated",
        )
    assert (repeated.status_code, repeated.json()["code"]) == (
        422,
        "invalid_photo_order",
    )
    assert _arrange(scene, scene.ana, []).status_code == 422
    too_many = [a] * (photo_requests.MAX_ARRANGED_PHOTOS + 1)
    assert _arrange(scene, scene.ana, too_many).json()["code"] == "validation_error"


def test_un_cursor_de_otro_modo_es_409(
    scene: PhotoScene, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(album_photos, "PHOTOS_PAGE_SIZE", 2)
    ids = _three(scene)
    cursor = _list(scene, scene.maria).json()["next_cursor"]
    assert cursor is not None
    _set_order(scene, scene.ana, "custom")

    response = _list(scene, scene.maria, cursor)

    assert (response.status_code, response.json()["code"]) == (
        409,
        "photo_order_changed",
    )
    first = _list(scene, scene.maria).json()
    second = _list(scene, scene.maria, first["next_cursor"]).json()
    assert [i["id"] for i in first["items"] + second["items"]] == ids
