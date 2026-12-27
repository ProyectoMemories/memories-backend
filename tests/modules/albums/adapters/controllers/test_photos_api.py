"""Fotos por HTTP contra PostgreSQL con cuatro cuentas (A4a: HU-17 a HU-19;
RN-05, RN-37, RN-38, RN-54, RN-55, RN-81, D60, D93, D98, RNF-02).

Pillow es el real; S3 es el doble en memoria (`photo_storage`).
"""

from fastapi.testclient import TestClient

from app.modules.albums.entities.photo import MAX_PHOTO_BYTES
from tests.modules.albums.adapters.controllers.album_accounts import ALBUMS
from tests.modules.albums.adapters.controllers.photo_accounts import (
    PNG,
    STORED_PNG,
    PhotoScene,
)
from tests.modules.albums.adapters.services.images import camera_photo
from tests.modules.albums.use_cases.photo_fakes import FakePhotoStorage
from tests.modules.users.adapters.controllers.accounts import bearer


def test_el_dueno_sube_una_foto_sin_dia(
    scene: PhotoScene, photo_storage: FakePhotoStorage
) -> None:
    response = scene.upload(scene.ana)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["taken_on"] == "2025-03-01"
    assert body["date_precision"] == "month"
    assert (body["width_px"], body["height_px"]) == (960, 720)
    assert body["uploaded_by"] == {
        "first_name": "Ana",
        "paternal_surname": "Ríos",
        "username": "ana.rios",
    }
    assert "file_key" not in body
    assert len(photo_storage.files) == 2  # el archivo y la miniatura


def test_el_editor_sube_el_lector_no_y_un_ajeno_no_ve_el_album(
    scene: PhotoScene, photo_storage: FakePhotoStorage
) -> None:
    date = {"year": "2024", "month": "2", "day": "29"}
    editor = scene.upload(scene.luis, PNG, date)
    assert editor.status_code == 201, editor.text
    assert editor.json()["date_precision"] == "day"

    viewer = scene.upload(scene.maria)
    stranger = scene.upload(scene.pedro)

    assert viewer.status_code == 403
    assert viewer.json()["code"] == "album_permission_denied"
    assert stranger.status_code == 404
    assert len(photo_storage.files) == 2  # solo la del editor


def test_rechaza_lo_que_no_es_imagen_lo_grande_y_la_fecha_mala(
    scene: PhotoScene, photo_storage: FakePhotoStorage
) -> None:
    not_image = scene.upload(scene.ana, b"%PDF-1.7 no soy una foto")
    too_big = scene.upload(scene.ana, b"\xff" * (MAX_PHOTO_BYTES + 1))
    future = scene.upload(scene.ana, date={"year": "2999", "month": "1"})
    no_year = scene.upload(scene.ana, date={"month": "3"})

    assert (not_image.status_code, not_image.json()["code"]) == (
        422,
        "unsupported_photo_type",
    )
    assert (too_big.status_code, too_big.json()["code"]) == (413, "photo_too_large")
    assert (future.status_code, future.json()["code"]) == (422, "invalid_photo_date")
    # El año siempre va (RN-85, D102): sin él, el formulario no es válido.
    assert (no_year.status_code, no_year.json()["code"]) == (422, "validation_error")
    assert photo_storage.files == {}


def test_sube_una_foto_solo_con_el_anio(scene: PhotoScene) -> None:
    # RN-85 (D102): el año basta; se guarda el 1 de enero.
    response = scene.upload(scene.ana, date={"year": "2019"})

    assert response.status_code == 201, response.text
    body = response.json()
    assert (body["taken_on"], body["date_precision"]) == ("2019-01-01", "year")


def test_todos_los_miembros_ven_la_lista_y_un_ajeno_no(scene: PhotoScene) -> None:
    older = scene.uploaded(scene.ana)
    newer = scene.upload(scene.luis, date={"year": "2026", "month": "1"}).json()["id"]

    for tokens in (scene.ana, scene.luis, scene.maria):
        response = scene.api.get(scene.photos, headers=bearer(tokens))
        assert response.status_code == 200
        body = response.json()
        assert [item["id"] for item in body["items"]] == [older, newer]  # D104
        assert body["next_cursor"] is None
    stranger = scene.api.get(scene.photos, headers=bearer(scene.pedro))
    assert stranger.status_code == 404


def test_el_archivo_guardado_no_trae_el_gps_ni_la_camara(scene: PhotoScene) -> None:
    photo = scene.uploaded(scene.luis, camera_photo())

    original = scene.api.get(
        f"{scene.photos}/{photo}/file", headers=bearer(scene.maria)
    )

    assert original.status_code == 200
    assert original.content[:2] == b"\xff\xd8"
    assert b"Exif" not in original.content  # ni GPS ni marca (RN-86)
    assert b"xmpmeta" not in original.content
    assert b"MarcaDeTelefono" not in original.content


def test_un_cursor_inventado_es_400(scene: PhotoScene) -> None:
    response = scene.api.get(
        scene.photos, headers=bearer(scene.ana), params={"cursor": "no-es-mio"}
    )

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_cursor"


def test_entrega_el_archivo_y_la_miniatura_con_cache(scene: PhotoScene) -> None:
    photo = scene.uploaded(scene.luis, PNG)
    headers = bearer(scene.maria)

    original = scene.api.get(f"{scene.photos}/{photo}/file", headers=headers)
    thumbnail = scene.api.get(f"{scene.photos}/{photo}/thumbnail", headers=headers)

    assert original.status_code == 200
    assert original.content == STORED_PNG
    assert original.headers["content-type"] == "image/png"
    assert original.headers["cache-control"] == "private, max-age=3600"
    assert original.headers["x-content-type-options"] == "nosniff"
    assert thumbnail.headers["content-type"] == "image/jpeg"
    assert thumbnail.content[:2] == b"\xff\xd8"
    again = scene.api.get(
        f"{scene.photos}/{photo}/file",
        headers={**headers, "If-None-Match": original.headers["etag"]},
    )
    assert again.status_code == 304
    assert again.content == b""


def test_dueno_editor_y_lector_descargan_la_foto(scene: PhotoScene) -> None:
    """A4c (RF-28, RN-05, D105): la app descarga con este mismo endpoint."""
    photo = scene.uploaded(scene.luis, PNG)

    for member in (scene.ana, scene.luis, scene.maria):
        response = scene.api.get(f"{scene.photos}/{photo}/file", headers=bearer(member))
        assert response.status_code == 200
        assert response.content == STORED_PNG


def test_un_ajeno_no_ve_los_archivos_ni_por_otro_album(scene: PhotoScene) -> None:
    photo = scene.uploaded(scene.ana)
    pedro_album = scene.new_album(scene.pedro, "Lo mío")

    for path in (
        f"{scene.photos}/{photo}/file",
        f"{scene.photos}/{photo}/thumbnail",
    ):
        assert scene.api.get(path, headers=bearer(scene.pedro)).status_code == 404
    # Su propio álbum con el id de la foto de Ana tampoco la trae (D60).
    other = f"{ALBUMS}/{pedro_album}/photos/{photo}/file"
    assert scene.api.get(other, headers=bearer(scene.pedro)).status_code == 404


def test_quien_borra_cada_foto(
    scene: PhotoScene, photo_storage: FakePhotoStorage
) -> None:
    of_ana = scene.uploaded(scene.ana)
    of_luis = scene.uploaded(scene.luis)

    def delete(tokens: dict[str, str], photo: str) -> int:
        url = f"{scene.photos}/{photo}"
        return scene.api.delete(url, headers=bearer(tokens)).status_code

    assert delete(scene.luis, of_ana) == 403  # RN-54: el editor, solo lo suyo
    assert delete(scene.maria, of_luis) == 403
    assert delete(scene.pedro, of_luis) == 404
    assert delete(scene.luis, of_luis) == 204
    assert delete(scene.ana, of_ana) == 204
    assert photo_storage.files == {}
    assert delete(scene.ana, of_ana) == 404


def test_borrar_el_album_borra_sus_archivos(
    scene: PhotoScene, photo_storage: FakePhotoStorage, db_client: TestClient
) -> None:
    scene.uploaded(scene.ana)
    scene.uploaded(scene.luis, PNG)

    response = db_client.delete(f"{ALBUMS}/{scene.album}", headers=bearer(scene.ana))

    assert response.status_code == 204
    assert photo_storage.files == {}


def test_si_s3_no_responde_es_503_con_su_codigo(
    scene: PhotoScene, photo_storage: FakePhotoStorage
) -> None:
    photo = scene.uploaded(scene.ana)
    photo_storage.failing = True

    upload = scene.upload(scene.ana)
    original = scene.api.get(f"{scene.photos}/{photo}/file", headers=bearer(scene.ana))

    for response in (upload, original):
        assert response.status_code == 503
        assert response.json()["code"] == "storage_unavailable"
    # La lista sale de la base: sigue funcionando.
    listed = scene.api.get(scene.photos, headers=bearer(scene.ana))
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["items"]] == [photo]
