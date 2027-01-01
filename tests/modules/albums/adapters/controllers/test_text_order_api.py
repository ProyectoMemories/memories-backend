"""El orden de los textos sueltos por HTTP contra PostgreSQL (A5b: HU-46 y
HU-47; RN-94, D60, D93, D109, RNF-02). Ana es dueña, Luis editor, María lectora
y Pedro no es miembro."""

import uuid
from typing import Any

import pytest

from app.modules.albums.adapters.controllers import description_requests
from app.modules.albums.use_cases import list_descriptions
from tests.modules.albums.adapters.controllers.album_accounts import ALBUMS, Tokens
from tests.modules.albums.adapters.controllers.photo_accounts import PNG, PhotoScene
from tests.modules.users.adapters.controllers.accounts import bearer


def _texts(scene: PhotoScene) -> str:
    return f"{ALBUMS}/{scene.album}/descriptions"


def _written(scene: PhotoScene, tokens: Tokens, text: str) -> str:
    response = scene.api.post(
        _texts(scene), headers=bearer(tokens), json={"text": text}
    )
    assert response.status_code == 201, response.text
    description_id: str = response.json()["id"]
    return description_id


def _arrange(scene: PhotoScene, tokens: Tokens, ids: list[str]) -> Any:
    return scene.api.put(
        f"{_texts(scene)}/order",
        headers=bearer(tokens),
        json={"description_ids": ids},
    )


def _list(scene: PhotoScene, tokens: Tokens, cursor: str | None = None) -> Any:
    params = {"cursor": cursor} if cursor else {}
    return scene.api.get(_texts(scene), headers=bearer(tokens), params=params)


def _ids(scene: PhotoScene, tokens: Tokens) -> list[str]:
    return [item["id"] for item in _list(scene, tokens).json()["items"]]


def _three(scene: PhotoScene) -> list[str]:
    return [_written(scene, scene.ana, word) for word in ("Uno", "Dos", "Tres")]


def test_el_dueno_y_el_editor_ordenan_y_el_nuevo_va_al_final(
    scene: PhotoScene,
) -> None:
    a, b, c = _three(scene)

    assert _arrange(scene, scene.luis, [c, a, b]).status_code == 204
    assert _ids(scene, scene.maria) == [c, a, b]

    assert _arrange(scene, scene.ana, [b, c, a]).status_code == 204
    new = _written(scene, scene.luis, "Cuatro")
    assert _ids(scene, scene.maria) == [b, c, a, new]


def test_ordenar_textos_no_toca_el_orden_de_las_fotos(scene: PhotoScene) -> None:
    photos = [scene.uploaded(scene.ana, PNG) for _ in range(2)]
    a, b, c = _three(scene)
    assert _arrange(scene, scene.ana, [c, b, a]).status_code == 204

    listed = scene.api.get(scene.photos, headers=bearer(scene.maria)).json()
    assert [item["id"] for item in listed["items"]] == photos


def test_el_lector_no_ordena_un_ajeno_recibe_404_y_sin_sesion_401(
    scene: PhotoScene,
) -> None:
    ids = _three(scene)

    assert _arrange(scene, scene.maria, ids[::-1]).status_code == 403
    assert _arrange(scene, scene.pedro, ids[::-1]).status_code == 404
    anonymous = scene.api.put(f"{_texts(scene)}/order", json={"description_ids": ids})
    assert anonymous.status_code == 401
    assert _ids(scene, scene.ana) == ids


def test_si_los_textos_cambiaron_409_y_con_repetidos_422(scene: PhotoScene) -> None:
    a, b, c = _three(scene)
    photo = scene.uploaded(scene.ana, PNG)
    of_photo = scene.api.put(
        f"{scene.photos}/{photo}/description",
        headers=bearer(scene.ana),
        json={"text": "De la foto"},
    ).json()["id"]

    missing = _arrange(scene, scene.ana, [a, b])
    alien = _arrange(scene, scene.ana, [a, b, c, str(uuid.uuid4())])
    photo_text = _arrange(scene, scene.ana, [a, b, c, of_photo])
    repeated = _arrange(scene, scene.ana, [a, b, c, a])

    for response in (missing, alien, photo_text):
        assert (response.status_code, response.json()["code"]) == (
            409,
            "text_order_outdated",
        )
    assert (repeated.status_code, repeated.json()["code"]) == (
        422,
        "invalid_text_order",
    )
    assert _arrange(scene, scene.ana, []).status_code == 422
    too_many = [a] * (description_requests.MAX_ARRANGED_TEXTS + 1)
    assert _arrange(scene, scene.ana, too_many).json()["code"] == "validation_error"
    assert _ids(scene, scene.ana) == [a, b, c]


def test_un_cursor_de_textos_de_antes_de_guardar_es_409(
    scene: PhotoScene, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(list_descriptions, "DESCRIPTIONS_PAGE_SIZE", 2)
    ids = _three(scene)
    cursor = _list(scene, scene.maria).json()["next_cursor"]
    assert cursor is not None
    assert _arrange(scene, scene.luis, ids[::-1]).status_code == 204

    response = _list(scene, scene.maria, cursor)

    assert (response.status_code, response.json()["code"]) == (
        409,
        "text_order_changed",
    )
    first = _list(scene, scene.maria).json()
    second = _list(scene, scene.maria, first["next_cursor"]).json()
    assert [i["id"] for i in first["items"] + second["items"]] == ids[::-1]
