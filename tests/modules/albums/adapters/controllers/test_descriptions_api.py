"""Descripciones por HTTP contra PostgreSQL con cuatro cuentas (A5: HU-35 a
HU-39; RN-36, RN-54, RN-60, RN-64, RN-90, RN-91, D60, D93, D106, RNF-02).

Ana es la dueña, Luis editor, María lectora y Pedro no es miembro.
"""

from typing import Any

import pytest

from tests.modules.albums.adapters.controllers.album_accounts import ALBUMS, Tokens
from tests.modules.albums.adapters.controllers.photo_accounts import PhotoScene
from tests.modules.users.adapters.controllers.accounts import bearer


def _texts(scene: PhotoScene, album: str | None = None) -> str:
    return f"{ALBUMS}/{album or scene.album}/descriptions"


def _write(scene: PhotoScene, tokens: Tokens, text: str = "Un día de lluvia") -> Any:
    return scene.api.post(_texts(scene), headers=bearer(tokens), json={"text": text})


def _written(scene: PhotoScene, tokens: Tokens, text: str = "Un día de lluvia") -> str:
    response = _write(scene, tokens, text)
    assert response.status_code == 201, response.text
    description_id: str = response.json()["id"]
    return description_id


def _on_photo(scene: PhotoScene, tokens: Tokens, photo: str, text: str) -> Any:
    url = f"{scene.photos}/{photo}/description"
    return scene.api.put(url, headers=bearer(tokens), json={"text": text})


def _list(scene: PhotoScene, tokens: Tokens, cursor: str | None = None) -> Any:
    params = {"cursor": cursor} if cursor else {}
    return scene.api.get(_texts(scene), headers=bearer(tokens), params=params)


def test_la_duena_escribe_un_texto_suelto(scene: PhotoScene) -> None:
    response = _write(scene, scene.ana, "  Llegamos de noche.  ")

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["text"] == "Llegamos de noche."
    assert body["photo_id"] is None
    assert body["written_by"] == {
        "first_name": "Ana",
        "paternal_surname": "Ríos",
        "username": "ana.rios",
    }
    assert (body["can_change"], body["can_delete"]) == (True, True)


def test_el_editor_escribe_la_lectora_no_y_pedro_no_ve_el_album(
    scene: PhotoScene,
) -> None:
    editor = _write(scene, scene.luis)
    viewer = _write(scene, scene.maria)
    stranger = _write(scene, scene.pedro)

    assert editor.status_code == 201, editor.text
    assert viewer.status_code == 403
    assert viewer.json()["code"] == "album_permission_denied"
    assert stranger.status_code == 404
    assert stranger.json()["code"] == "not_found"


@pytest.mark.parametrize("text", ["", "   ", "a" * 2001])
def test_un_texto_vacio_o_largo_da_422(scene: PhotoScene, text: str) -> None:
    response = _write(scene, scene.ana, text)

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_description"


def test_todos_los_miembros_ven_los_sueltos_y_pedro_no(scene: PhotoScene) -> None:
    first = _written(scene, scene.ana, "Primero")
    second = _written(scene, scene.luis, "Segundo")

    seen = _list(scene, scene.maria)

    assert seen.status_code == 200, seen.text
    items = seen.json()["items"]
    # Sin ordenar, el primero que se escribió va primero (RN-94).
    assert [item["id"] for item in items] == [first, second]
    assert all(not i["can_change"] and not i["can_delete"] for i in items)
    assert _list(scene, scene.pedro).status_code == 404


def test_la_lista_va_de_a_30_con_cursor(scene: PhotoScene) -> None:
    for number in range(31):
        _written(scene, scene.ana, f"Texto {number}")

    first = _list(scene, scene.ana).json()
    second = _list(scene, scene.ana, first["next_cursor"]).json()

    assert len(first["items"]) == 30
    assert [item["text"] for item in second["items"]] == ["Texto 30"]
    assert second["next_cursor"] is None
    assert _list(scene, scene.ana, "no-es-un-cursor").status_code == 400


def test_el_album_dice_cuantos_textos_sueltos_tiene(scene: PhotoScene) -> None:
    _written(scene, scene.ana)
    _written(scene, scene.luis)
    photo = scene.uploaded(scene.ana)
    assert _on_photo(scene, scene.ana, photo, "De la foto").status_code == 200

    album = scene.api.get(f"{ALBUMS}/{scene.album}", headers=bearer(scene.maria))

    assert album.json()["standalone_description_count"] == 2


def test_quien_subio_la_foto_le_pone_texto_y_la_foto_lo_trae(
    scene: PhotoScene,
) -> None:
    photo = scene.uploaded(scene.luis)

    response = _on_photo(scene, scene.luis, photo, " Atardecer ")

    assert response.status_code == 200, response.text
    assert response.json()["photo_id"] == photo
    listed = scene.api.get(scene.photos, headers=bearer(scene.maria)).json()
    shown = listed["items"][0]["description"]
    assert shown["text"] == "Atardecer"
    assert shown["written_by"]["username"] == "luis.paz"
    assert (shown["can_change"], shown["can_delete"]) == (False, False)
    without = scene.uploaded(scene.ana)
    listed = scene.api.get(scene.photos, headers=bearer(scene.ana)).json()
    by_id = {item["id"]: item for item in listed["items"]}
    assert by_id[without]["description"] is None


def test_el_texto_de_la_foto_por_rol(scene: PhotoScene) -> None:
    photo = scene.uploaded(scene.ana)

    editor = _on_photo(scene, scene.luis, photo, "De Luis")
    viewer = _on_photo(scene, scene.maria, photo, "De María")
    stranger = _on_photo(scene, scene.pedro, photo, "De Pedro")

    assert editor.status_code == 403  # la foto es de Ana (RN-91)
    assert viewer.status_code == 403
    assert stranger.status_code == 404


def test_otro_texto_en_la_foto_lo_reemplaza(scene: PhotoScene) -> None:
    photo = scene.uploaded(scene.luis)
    first = _on_photo(scene, scene.luis, photo, "Primero").json()

    second = _on_photo(scene, scene.ana, photo, "De Ana")  # la dueña puede
    luis_again = _on_photo(scene, scene.luis, photo, "Otra vez Luis")

    assert second.status_code == 200, second.text
    assert second.json()["id"] == first["id"]
    assert second.json()["written_by"]["username"] == "ana.rios"
    assert luis_again.status_code == 403  # ahora el texto es de Ana


def test_una_foto_de_otro_album_da_404(scene: PhotoScene) -> None:
    other = scene.new_album(scene.ana, "Otro álbum")
    foreign = scene.upload(scene.ana, album=other).json()["id"]

    response = _on_photo(scene, scene.ana, foreign, "Hola")

    assert response.status_code == 404


def test_borrar_la_foto_borra_su_texto(scene: PhotoScene) -> None:
    photo = scene.uploaded(scene.ana)
    text = _on_photo(scene, scene.ana, photo, "De la foto").json()["id"]
    deleted = scene.api.delete(f"{scene.photos}/{photo}", headers=bearer(scene.ana))
    assert deleted.status_code == 204

    response = scene.api.delete(f"{_texts(scene)}/{text}", headers=bearer(scene.ana))

    assert response.status_code == 404  # RN-64: ya no existe


def test_solo_su_autor_corrige_un_texto(scene: PhotoScene) -> None:
    text = _written(scene, scene.luis, "Con un eror")
    url = f"{_texts(scene)}/{text}"

    owner = scene.api.patch(url, headers=bearer(scene.ana), json={"text": "X"})
    viewer = scene.api.patch(url, headers=bearer(scene.maria), json={"text": "X"})
    stranger = scene.api.patch(url, headers=bearer(scene.pedro), json={"text": "X"})
    author = scene.api.patch(
        url, headers=bearer(scene.luis), json={"text": "Sin error"}
    )

    assert owner.status_code == 403  # RN-90
    assert viewer.status_code == 403
    assert stranger.status_code == 404
    assert author.status_code == 200, author.text
    assert author.json()["text"] == "Sin error"
    assert author.json()["updated_at"] >= author.json()["created_at"]


def test_lo_borran_su_autor_o_la_duena(scene: PhotoScene) -> None:
    mine = _written(scene, scene.luis, "De Luis")
    another = _written(scene, scene.luis, "Otro de Luis")
    hers = _written(scene, scene.ana, "De Ana")

    def delete(tokens: Tokens, description_id: str) -> int:
        url = f"{_texts(scene)}/{description_id}"
        status: int = scene.api.delete(url, headers=bearer(tokens)).status_code
        return status

    assert delete(scene.pedro, mine) == 404
    assert delete(scene.maria, mine) == 403
    assert delete(scene.luis, hers) == 403
    assert delete(scene.luis, mine) == 204
    assert delete(scene.ana, another) == 204
    remaining = [item["id"] for item in _list(scene, scene.ana).json()["items"]]
    assert remaining == [hers]


def test_un_texto_de_otro_album_da_404_aunque_el_id_exista(
    scene: PhotoScene,
) -> None:
    other = scene.new_album(scene.ana, "Otro álbum")
    response = scene.api.post(
        _texts(scene, other), headers=bearer(scene.ana), json={"text": "Ajeno"}
    )
    foreign = response.json()["id"]
    url = f"{_texts(scene)}/{foreign}"

    patched = scene.api.patch(url, headers=bearer(scene.ana), json={"text": "X"})
    deleted = scene.api.delete(url, headers=bearer(scene.ana))

    assert (patched.status_code, deleted.status_code) == (404, 404)


def test_editar_el_album_y_su_portada_tambien_traen_el_conteo(
    scene: PhotoScene,
) -> None:
    _written(scene, scene.ana)
    photo = scene.uploaded(scene.ana)
    album = f"{ALBUMS}/{scene.album}"

    edited = scene.api.patch(album, headers=bearer(scene.ana), json={"name": "Cusco"})
    cover = scene.api.put(
        scene.cover, headers=bearer(scene.ana), json={"photo_id": photo}
    )

    assert edited.json()["standalone_description_count"] == 1
    assert cover.json()["standalone_description_count"] == 1


def test_el_autor_corrige_el_texto_de_su_foto_por_id(scene: PhotoScene) -> None:
    photo = scene.uploaded(scene.luis)
    text = _on_photo(scene, scene.luis, photo, "Uno").json()["id"]
    url = f"{_texts(scene)}/{text}"

    response = scene.api.patch(url, headers=bearer(scene.luis), json={"text": "Dos"})

    assert response.status_code == 200, response.text
    assert (response.json()["photo_id"], response.json()["text"]) == (photo, "Dos")
    assert response.json()["can_change"]


def test_un_cuerpo_enorme_se_rechaza_sin_llegar_al_caso_de_uso(
    scene: PhotoScene,
) -> None:
    response = _write(scene, scene.ana, "a" * 4001)

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
