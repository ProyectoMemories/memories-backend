"""El lugar y editar la fecha por HTTP contra PostgreSQL (A4b: HU-22, HU-23,
HU-25; RN-83, RN-84, RN-55, RN-81, D60, D93, RNF-02).

Escena: Ana dueña, Luis editor, María lectora y Pedro, que no es miembro.
"""

from typing import Any

from tests.modules.albums.adapters.controllers.album_accounts import Tokens
from tests.modules.albums.adapters.controllers.photo_accounts import JPEG, PhotoScene
from tests.modules.users.adapters.controllers.accounts import bearer

CUSCO = {"name": "Machu Picchu, Cusco", "latitude": -13.163141, "longitude": -72.545872}
LIMA = {"name": "Lima", "latitude": -12.0464, "longitude": -77.0428}


def _upload_with(scene: PhotoScene, tokens: Tokens, fields: dict[str, str]) -> Any:
    return scene.api.post(
        scene.photos,
        headers=bearer(tokens),
        files={"file": ("foto.jpg", JPEG, "image/jpeg")},
        data={"year": "2025", "month": "3", **fields},
    )


def _patch(scene: PhotoScene, tokens: Tokens, photo_id: str, body: object) -> Any:
    return scene.api.patch(
        f"{scene.photos}/{photo_id}", headers=bearer(tokens), json=body
    )


def test_sube_con_lugar_y_la_lista_lo_trae(scene: PhotoScene) -> None:
    fields = {
        "location_name": "Machu Picchu, Cusco",
        "latitude": "-13.16314149",
        "longitude": "-72.545872",
    }
    created = _upload_with(scene, scene.luis, fields)

    assert created.status_code == 201, created.text
    assert created.json()["location"] == CUSCO
    listed = scene.api.get(scene.photos, headers=bearer(scene.maria)).json()
    assert listed["items"][0]["location"] == CUSCO


def test_sin_lugar_la_foto_trae_location_null(scene: PhotoScene) -> None:
    response = scene.upload(scene.ana)
    assert response.json()["location"] is None


def test_un_lugar_a_medias_al_subir_es_422(scene: PhotoScene) -> None:
    half = _upload_with(scene, scene.ana, {"location_name": "Lima"})
    outside = _upload_with(
        scene,
        scene.ana,
        {"location_name": "Lima", "latitude": "95", "longitude": "-77"},
    )

    for response in (half, outside):
        assert response.status_code == 422
        assert response.json()["code"] == "invalid_location"
    listed = scene.api.get(scene.photos, headers=bearer(scene.ana)).json()
    assert listed["items"] == []


def test_quien_la_subio_cambia_fecha_y_lugar(scene: PhotoScene) -> None:
    photo_id = scene.uploaded(scene.luis)

    response = _patch(
        scene,
        scene.luis,
        photo_id,
        {"year": 2020, "month": 1, "day": 1, "location": CUSCO},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["taken_on"], body["date_precision"]) == ("2020-01-01", "day")
    assert body["location"] == CUSCO


def test_el_dueno_cambia_la_del_editor_y_quita_el_lugar(scene: PhotoScene) -> None:
    photo_id = scene.uploaded(scene.luis)
    _patch(scene, scene.luis, photo_id, {"location": LIMA})

    response = _patch(scene, scene.ana, photo_id, {"location": None})

    assert response.status_code == 200, response.text
    assert response.json()["location"] is None
    assert response.json()["taken_on"] == "2025-03-01"  # no la mandó


def test_editor_con_foto_ajena_lector_y_ajeno_no_cambian(scene: PhotoScene) -> None:
    photo_id = scene.uploaded(scene.ana)
    body = {"location": LIMA}

    editor = _patch(scene, scene.luis, photo_id, body)
    viewer = _patch(scene, scene.maria, photo_id, body)
    stranger = _patch(scene, scene.pedro, photo_id, body)

    assert (editor.status_code, editor.json()["code"]) == (
        403,
        "album_permission_denied",
    )
    assert viewer.status_code == 403
    assert stranger.status_code == 404
    listed = scene.api.get(scene.photos, headers=bearer(scene.ana)).json()
    assert listed["items"][0]["location"] is None


def test_una_foto_de_otro_album_es_404(scene: PhotoScene) -> None:
    other = scene.new_album(scene.ana, "Otro álbum")
    photo_id = scene.uploaded(scene.ana)

    response = scene.api.patch(
        f"/api/v1/albums/{other}/photos/{photo_id}",
        headers=bearer(scene.ana),
        json={"location": LIMA},
    )

    assert response.status_code == 404


def test_sin_anio_o_futura_es_invalid_photo_date(scene: PhotoScene) -> None:
    photo_id = scene.uploaded(scene.ana)

    no_year = _patch(scene, scene.ana, photo_id, {"month": 5})
    no_date = _patch(scene, scene.ana, photo_id, {"year": None})
    day_no_month = _patch(scene, scene.ana, photo_id, {"year": 2020, "day": 5})
    future = _patch(scene, scene.ana, photo_id, {"year": 2999, "month": 1, "day": None})

    for response in (no_year, no_date, day_no_month, future):
        assert response.status_code == 422, response.text
        assert response.json()["code"] == "invalid_photo_date"


def test_lo_que_falta_de_la_fecha_cuenta_como_null(scene: PhotoScene) -> None:
    # P4 de A4d: la fecha va completa; sin día es mes y año, sin mes es el año.
    photo_id = scene.uploaded(scene.ana)

    month = _patch(scene, scene.ana, photo_id, {"year": 2024, "month": 7})
    assert (month.json()["taken_on"], month.json()["date_precision"]) == (
        "2024-07-01",
        "month",
    )
    year = _patch(scene, scene.ana, photo_id, {"year": 2018, "month": None})
    assert (year.json()["taken_on"], year.json()["date_precision"]) == (
        "2018-01-01",
        "year",
    )


def test_el_lugar_a_medias_al_editar_es_invalid_location(scene: PhotoScene) -> None:
    photo_id = scene.uploaded(scene.ana)

    for location in ({}, {"name": "Lima"}, {**LIMA, "longitude": 200}):
        response = _patch(scene, scene.ana, photo_id, {"location": location})
        assert response.status_code == 422, response.text
        assert response.json()["code"] == "invalid_location"


def test_campos_desconocidos_y_sin_sesion(scene: PhotoScene) -> None:
    photo_id = scene.uploaded(scene.ana)

    unknown = _patch(scene, scene.ana, photo_id, {"uploaded_by": "otro"})
    anonymous = scene.api.patch(f"{scene.photos}/{photo_id}", json={})

    assert unknown.status_code == 422
    assert unknown.json()["code"] == "validation_error"
    assert anonymous.status_code == 401


def test_cuerpo_vacio_devuelve_la_foto_igual(scene: PhotoScene) -> None:
    photo_id = scene.uploaded(scene.ana)
    response = _patch(scene, scene.ana, photo_id, {})
    assert response.status_code == 200
    assert response.json()["id"] == photo_id
