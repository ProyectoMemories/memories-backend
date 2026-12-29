"""Recuerdos por HTTP contra PostgreSQL con cuatro cuentas (M1: HU-01 a HU-06;
RN-31, RN-33, RN-56 a RN-59, D60, RNF-02).

Ana es la dueña, Luis editor, María lectora y Pedro no es miembro. Las
páginas se arman de verdad con Pillow; S3 es el doble en memoria.
"""

import io
import uuid
from collections.abc import Callable
from typing import Any

import pytest
from PIL import Image

from tests.modules.albums.adapters.controllers.album_accounts import ALBUMS, Tokens
from tests.modules.albums.adapters.controllers.photo_accounts import PhotoScene
from tests.modules.albums.use_cases.photo_fakes import FakePhotoStorage
from tests.modules.memories.use_cases.fakes import FakePageStorage
from tests.modules.users.adapters.controllers.accounts import bearer


def _memories(scene: PhotoScene, album: str | None = None) -> str:
    return f"{ALBUMS}/{album or scene.album}/memories"


def _generate(
    scene: PhotoScene, tokens: Tokens, items: list[dict[str, Any]], title: str = "Cusco"
) -> Any:
    return scene.api.post(
        _memories(scene), headers=bearer(tokens), json={"title": title, "items": items}
    )


def _generated(scene: PhotoScene, tokens: Tokens, photos: int = 1) -> str:
    items = [{"photo_id": scene.uploaded(scene.ana)} for _ in range(photos)]
    response = _generate(scene, tokens, items)
    assert response.status_code == 202, response.text
    memory_id: str = response.json()["id"]
    return memory_id


def _text(scene: PhotoScene, text: str = "Llegamos de noche.") -> str:
    url = f"{ALBUMS}/{scene.album}/descriptions"
    response = scene.api.post(url, headers=bearer(scene.ana), json={"text": text})
    assert response.status_code == 201, response.text
    description_id: str = response.json()["id"]
    return description_id


def _photo_with_text(scene: PhotoScene, text: str) -> str:
    photo = scene.uploaded(scene.ana)
    url = f"{scene.photos}/{photo}/description"
    response = scene.api.put(url, headers=bearer(scene.ana), json={"text": text})
    assert response.status_code == 200, response.text
    return photo


def test_recorrido_completo_generar_ver_bajar_y_borrar(
    scene: PhotoScene, page_storage: FakePageStorage
) -> None:
    beach = _photo_with_text(scene, "En la plaza")
    items: list[dict[str, Any]] = [
        {"photo_id": beach, "with_description": True},
        {"description_id": _text(scene)},
        {"photo_id": scene.uploaded(scene.ana)},
    ]

    created = _generate(scene, scene.ana, items, "  Amanecer  ")

    assert created.status_code == 202, created.text
    body = created.json()
    assert (body["title"], body["output_type"]) == ("Amanecer", "book")
    assert (body["photo_count"], body["text_count"]) == (2, 2)
    assert body["created_by"]["username"] == "ana.rios"
    # El armado corrió después de responder: ya está listo.
    url = f"{_memories(scene)}/{body['id']}"
    shown = scene.api.get(url, headers=bearer(scene.maria)).json()
    # Una página por foto: el texto suelto va con la plaza (RN-93).
    assert (shown["status"], shown["page_count"]) == ("ready", 2)
    assert shown["can_delete"] is False

    page = scene.api.get(f"{url}/pages/1/file", headers=bearer(scene.maria))
    assert page.status_code == 200
    assert page.headers["content-type"] == "image/jpeg"
    assert page.headers["cache-control"] == "private, max-age=3600"
    assert Image.open(io.BytesIO(page.content)).size == (1440, 1800)
    mini = scene.api.get(f"{url}/pages/2/thumbnail", headers=bearer(scene.maria))
    assert Image.open(io.BytesIO(mini.content)).size == (480, 600)
    album = scene.api.get(f"{ALBUMS}/{scene.album}", headers=bearer(scene.ana))
    assert album.json()["memory_count"] == 1

    deleted = scene.api.delete(url, headers=bearer(scene.ana))

    assert deleted.status_code == 204
    assert scene.api.get(url, headers=bearer(scene.ana)).status_code == 404
    assert page_storage.files == {}


def test_solo_fotos_es_un_collage_de_una_pagina(scene: PhotoScene) -> None:
    memory_id = _generated(scene, scene.luis, photos=3)

    url = f"{_memories(scene)}/{memory_id}"
    shown = scene.api.get(url, headers=bearer(scene.luis)).json()
    assert (shown["output_type"], shown["page_count"]) == ("collage", 1)
    assert shown["can_delete"] is True  # el editor que lo generó
    missing = scene.api.get(f"{url}/pages/2/file", headers=bearer(scene.luis))
    assert missing.status_code == 404


def test_la_lectora_no_genera_y_pedro_no_ve_el_album(scene: PhotoScene) -> None:
    items = [{"photo_id": scene.uploaded(scene.ana)}]
    memory_id = _generated(scene, scene.ana)
    url = f"{_memories(scene)}/{memory_id}"

    viewer = _generate(scene, scene.maria, items)
    assert (viewer.status_code, viewer.json()["code"]) == (
        403,
        "album_permission_denied",
    )
    pedro = bearer(scene.pedro)
    assert _generate(scene, scene.pedro, items).status_code == 404
    assert scene.api.get(_memories(scene), headers=pedro).status_code == 404
    assert scene.api.get(url, headers=pedro).status_code == 404
    assert scene.api.get(f"{url}/pages/1/file", headers=pedro).status_code == 404
    assert scene.api.delete(url, headers=pedro).status_code == 404


def test_todos_los_miembros_ven_la_lista(scene: PhotoScene) -> None:
    first, second = _generated(scene, scene.ana), _generated(scene, scene.luis)

    for tokens in (scene.ana, scene.luis, scene.maria):
        listed = scene.api.get(_memories(scene), headers=bearer(tokens))
        assert listed.status_code == 200
        body = listed.json()
        assert [item["id"] for item in body["items"]] == [second, first]
        assert body["next_cursor"] is None


def test_quien_borra_que(scene: PhotoScene) -> None:
    by_ana, by_luis = _generated(scene, scene.ana), _generated(scene, scene.luis)
    url = _memories(scene)

    assert (
        scene.api.delete(f"{url}/{by_luis}", headers=bearer(scene.maria)).status_code
        == 403
    )
    assert (
        scene.api.delete(f"{url}/{by_ana}", headers=bearer(scene.luis)).status_code
        == 403
    )
    assert (
        scene.api.delete(f"{url}/{by_luis}", headers=bearer(scene.luis)).status_code
        == 204
    )
    assert (
        scene.api.delete(f"{url}/{by_ana}", headers=bearer(scene.ana)).status_code
        == 204
    )


def test_un_recuerdo_de_otro_album_con_ids_validos_es_404(scene: PhotoScene) -> None:
    memory_id = _generated(scene, scene.ana)
    other = scene.new_album(scene.ana, "Otro viaje")
    url = f"{_memories(scene, other)}/{memory_id}"

    assert scene.api.get(url, headers=bearer(scene.ana)).status_code == 404
    page = scene.api.get(f"{url}/pages/1/file", headers=bearer(scene.ana))
    assert page.status_code == 404
    assert scene.api.delete(url, headers=bearer(scene.ana)).status_code == 404


def test_un_elemento_de_otro_album_es_422_sin_decir_si_existe(
    scene: PhotoScene,
) -> None:
    other = scene.new_album(scene.ana, "Otro viaje")
    foreign = scene.upload(scene.ana, album=other).json()["id"]

    of_other = _generate(scene, scene.ana, [{"photo_id": foreign}])
    unknown = _generate(scene, scene.ana, [{"photo_id": str(uuid.uuid4())}])

    assert of_other.status_code == unknown.status_code == 422
    assert of_other.json() == unknown.json()
    assert of_other.json()["code"] == "invalid_memory"


@pytest.mark.parametrize(
    "body",
    [
        {"title": "   ", "items": "una foto"},
        {"title": "x" * 101, "items": "una foto"},
        {"title": "Cusco", "items": []},
        {"title": "Cusco", "items": "once fotos"},
        {"title": "Cusco", "items": "foto y texto a la vez"},
        {"title": "Cusco", "items": "con su texto sin texto"},
        {"title": "Cusco", "items": "la misma foto dos veces"},
        {"title": "Cusco", "items": "el texto de una foto como suelto"},
    ],
    ids=[
        "titulo-vacio",
        "titulo-largo",
        "sin-elementos",
        "once-fotos",
        "ambos",
        "sin-texto",
        "repetida",
        "texto-de-foto",
    ],
)
def test_lo_que_no_cumple_las_reglas_es_invalid_memory(
    scene: PhotoScene, body: dict[str, Any]
) -> None:
    photo = scene.uploaded(scene.ana)
    # Cada caso arma lo suyo solo si se usa: un texto en la foto cambiaría
    # el caso "con su texto sin texto".
    items: dict[str, Callable[[], list[dict[str, Any]]]] = {
        "una foto": lambda: [{"photo_id": photo}],
        "once fotos": lambda: [{"photo_id": photo}] * 11,
        "foto y texto a la vez": lambda: [
            {"photo_id": photo, "description_id": _text(scene)}
        ],
        "con su texto sin texto": lambda: [
            {"photo_id": photo, "with_description": True}
        ],
        "la misma foto dos veces": lambda: [{"photo_id": photo}, {"photo_id": photo}],
        "el texto de una foto como suelto": lambda: [
            {"description_id": _photo_text_id(scene, photo)}
        ],
    }
    chosen = body["items"]
    chosen_items = items[chosen]() if isinstance(chosen, str) else chosen
    payload = {**body, "items": chosen_items}

    response = scene.api.post(_memories(scene), headers=bearer(scene.ana), json=payload)

    assert response.status_code == 422, response.text
    assert response.json()["code"] == "invalid_memory"


def test_un_cursor_inventado_es_400(scene: PhotoScene) -> None:
    response = scene.api.get(
        _memories(scene), headers=bearer(scene.ana), params={"cursor": "inventado"}
    )
    assert (response.status_code, response.json()["code"]) == (400, "invalid_cursor")


def test_sin_sesion_es_401(scene: PhotoScene) -> None:
    assert scene.api.get(_memories(scene)).status_code == 401


def test_si_falta_el_archivo_de_una_foto_queda_fallido(
    scene: PhotoScene, photo_storage: FakePhotoStorage
) -> None:
    photo = scene.uploaded(scene.ana)
    photo_storage.files.clear()  # S3 perdió el original

    created = _generate(scene, scene.ana, [{"photo_id": photo}])

    url = f"{_memories(scene)}/{created.json()['id']}"
    shown = scene.api.get(url, headers=bearer(scene.ana)).json()
    assert (shown["status"], shown["page_count"]) == ("failed", 0)
    album = scene.api.get(f"{ALBUMS}/{scene.album}", headers=bearer(scene.ana))
    assert album.json()["memory_count"] == 0  # los fallidos no cuentan (P6)


def _photo_text_id(scene: PhotoScene, photo: str) -> str:
    url = f"{scene.photos}/{photo}/description"
    response = scene.api.put(url, headers=bearer(scene.ana), json={"text": "Hola"})
    assert response.status_code == 200, response.text
    description_id: str = response.json()["id"]
    return description_id


def test_la_miniatura_tambien_es_404_afuera_y_desde_otro_album(
    scene: PhotoScene,
) -> None:
    memory_id = _generated(scene, scene.ana)
    other = scene.new_album(scene.ana, "Otro viaje")
    thumbnail = "pages/1/thumbnail"

    outsider = scene.api.get(
        f"{_memories(scene)}/{memory_id}/{thumbnail}", headers=bearer(scene.pedro)
    )
    elsewhere = scene.api.get(
        f"{_memories(scene, other)}/{memory_id}/{thumbnail}", headers=bearer(scene.ana)
    )

    assert outsider.status_code == elsewhere.status_code == 404


def test_un_recuerdo_fallido_se_borra(
    scene: PhotoScene, photo_storage: FakePhotoStorage
) -> None:
    photo = scene.uploaded(scene.ana)
    photo_storage.files.clear()
    memory_id = _generate(scene, scene.luis, [{"photo_id": photo}]).json()["id"]

    response = scene.api.delete(
        f"{_memories(scene)}/{memory_id}", headers=bearer(scene.luis)
    )

    assert response.status_code == 204


def test_si_s3_no_responde_bajar_una_pagina_es_503(
    scene: PhotoScene, page_storage: FakePageStorage
) -> None:
    memory_id = _generated(scene, scene.ana)
    page_storage.failing = True

    response = scene.api.get(
        f"{_memories(scene)}/{memory_id}/pages/1/file", headers=bearer(scene.ana)
    )

    assert (response.status_code, response.json()["code"]) == (
        503,
        "storage_unavailable",
    )
