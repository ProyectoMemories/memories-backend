"""El lugar al subir y cambiar la fecha y el lugar (A4b, HU-22, HU-25).

Reglas: RN-83 (quién cambia), RN-84 (el lugar completo), RN-55, RN-62 y RN-81
(la fecha), RN-15 (cuenta eliminada), D60.
"""

import uuid
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    AlbumNotFoundError,
    AlbumPermissionDeniedError,
    InvalidLocationError,
    InvalidPhotoDateError,
    PhotoNotFoundError,
)
from app.modules.albums.entities.photo import (
    DatePrecision,
    PhotoDate,
    PhotoLocation,
)
from app.modules.albums.use_cases.album_photos import (
    DateParts,
    LocationParts,
    PhotoChanges,
)
from tests.modules.albums.use_cases.photo_scene import Photos

CUSCO = LocationParts("Machu Picchu, Cusco", -13.1631, -72.545)
LIMA = LocationParts("Lima", -12.0464, -77.0428)


def _set_location(parts: LocationParts | None) -> PhotoChanges:
    return PhotoChanges(location_sent=True, location=parts)


# ─── Lugar al subir (HU-22) ────────────────────────────────────────────────


def test_sube_con_lugar_y_la_respuesta_lo_trae(photos: Photos) -> None:
    view = photos.upload(location=CUSCO)
    assert view.photo.location == PhotoLocation(
        "Machu Picchu, Cusco", Decimal("-13.163100"), Decimal("-72.545000")
    )


def test_sin_lugar_sube_igual(photos: Photos) -> None:
    assert photos.upload().photo.location is None


@pytest.mark.parametrize(
    "parts",
    [
        LocationParts("Lima"),
        LocationParts(None, -12.0, -77.0),
        LocationParts("Lima", 91, -77.0),
        LocationParts("  ", -12.0, -77.0),
    ],
)
def test_un_lugar_a_medias_o_invalido_no_sube_nada(
    photos: Photos, parts: LocationParts
) -> None:
    with pytest.raises(InvalidLocationError):
        photos.upload(location=parts)
    assert photos.storage.files == {}
    assert photos.gateway.photos == {}


# ─── Cambiar (HU-25) ───────────────────────────────────────────────────────


def test_el_editor_cambia_fecha_y_lugar_de_su_foto(photos: Photos) -> None:
    photo = photos.upload(photos.editor).photo
    commits = photos.uow.commits

    view = photos.update(
        photos.editor,
        photo.id,
        PhotoChanges(date=DateParts(2020, 1, None), location_sent=True, location=LIMA),
    )

    assert view.photo.taken_on == PhotoDate(date(2020, 1, 1), DatePrecision.MONTH)
    assert view.photo.location is not None and view.photo.location.name == "Lima"
    assert photos.gateway.photos[photo.id] == view.photo
    assert photos.uow.commits == commits + 1


def test_lo_que_no_se_manda_no_cambia(photos: Photos) -> None:
    photo = photos.upload(location=CUSCO).photo

    view = photos.update(photos.owner, photo.id, PhotoChanges(DateParts(2025, 7, 9)))

    assert view.photo.location == photo.location
    assert view.photo.taken_on == PhotoDate(date(2025, 7, 9), DatePrecision.DAY)


def test_mandar_el_lugar_vacio_lo_quita(photos: Photos) -> None:
    photo = photos.upload(location=CUSCO).photo
    view = photos.update(photos.owner, photo.id, _set_location(None))
    assert view.photo.location is None
    assert view.photo.taken_on == photo.taken_on


def test_sin_cambios_no_escribe(photos: Photos) -> None:
    photo = photos.upload().photo
    commits = photos.uow.commits

    view = photos.update(photos.owner, photo.id, PhotoChanges())

    assert view.photo == photo
    assert (photos.gateway.updates, photos.uow.commits) == (0, commits)


def test_el_dueno_cambia_la_de_un_editor(photos: Photos) -> None:
    photo = photos.upload(photos.editor).photo
    view = photos.update(photos.owner, photo.id, _set_location(LIMA))
    assert view.photo.location is not None


def test_un_editor_no_cambia_la_de_otro(photos: Photos) -> None:
    photo = photos.upload(photos.owner).photo
    with pytest.raises(AlbumPermissionDeniedError):
        photos.update(photos.editor, photo.id, _set_location(LIMA))
    assert photos.gateway.photos[photo.id] == photo


def test_el_lector_no_cambia_nada(photos: Photos) -> None:
    photo = photos.upload().photo
    with pytest.raises(AlbumPermissionDeniedError):
        photos.update(photos.viewer, photo.id, _set_location(LIMA))


def test_la_foto_de_una_cuenta_eliminada_solo_la_cambia_el_dueno(
    photos: Photos,
) -> None:
    photo = photos.upload(photos.editor).photo
    photos.gateway.photos[photo.id] = replace(photo, uploaded_by=None)

    with pytest.raises(AlbumPermissionDeniedError):
        photos.update(photos.editor, photo.id, _set_location(LIMA))
    photos.update(photos.owner, photo.id, _set_location(LIMA))


def test_un_album_ajeno_o_una_foto_que_no_existe_es_404(photos: Photos) -> None:
    photo = photos.upload().photo
    stranger = photos.scene.kit.people.register("x@ejemplo.pe")
    with pytest.raises(AlbumNotFoundError):
        photos.update(stranger, photo.id, _set_location(LIMA))
    with pytest.raises(PhotoNotFoundError):
        photos.update(photos.owner, uuid.uuid4(), _set_location(LIMA))


def test_rechaza_una_fecha_futura(photos: Photos) -> None:
    photo = photos.upload().photo
    tomorrow = photos.scene.kit.now.date() + timedelta(days=1)
    with pytest.raises(InvalidPhotoDateError):
        photos.update(
            photos.owner,
            photo.id,
            PhotoChanges(DateParts(tomorrow.year, tomorrow.month, tomorrow.day)),
        )


@pytest.mark.parametrize(
    "parts", [LocationParts(), LocationParts("Lima", -12.0), LocationParts("", 1, 1)]
)
def test_un_lugar_a_medias_no_cambia_nada(photos: Photos, parts: LocationParts) -> None:
    photo = photos.upload(location=CUSCO).photo
    with pytest.raises(InvalidLocationError):
        photos.update(photos.owner, photo.id, _set_location(parts))
    assert photos.gateway.photos[photo.id] == photo


def test_cambiar_la_fecha_la_mueve_en_la_lista(photos: Photos) -> None:
    old = photos.upload(year=2020, month=1, day=None).photo
    new = photos.upload(year=2026, month=3, day=1).photo

    photos.update(photos.owner, old.id, PhotoChanges(DateParts(2026, 5, None)))

    page = photos.list_case.execute(photos.owner, photos.album, None)
    assert [item.photo.id for item in page.items] == [old.id, new.id]


def test_un_editor_que_paso_a_lector_ya_no_cambia_su_foto(photos: Photos) -> None:
    photo = photos.upload(photos.editor).photo
    photos.scene.kit.albums.members[(photos.album, photos.editor)] = AlbumRole.VIEWER
    with pytest.raises(AlbumPermissionDeniedError):
        photos.update(photos.editor, photo.id, _set_location(LIMA))
