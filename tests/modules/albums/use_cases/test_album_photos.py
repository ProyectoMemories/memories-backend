"""Subir, listar, ver y borrar fotos (A4a, HU-17 a HU-19, RN-05, RN-54, D97)."""

import uuid
from dataclasses import replace
from datetime import date, timedelta

import pytest

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    AlbumNotFoundError,
    AlbumPermissionDeniedError,
    InvalidPhotoDateError,
    PhotoNotFoundError,
    PhotoTooLargeError,
    UnsupportedPhotoTypeError,
)
from app.modules.albums.entities.photo import (
    MAX_PHOTO_BYTES,
    PHOTOS_PAGE_SIZE,
    DatePrecision,
)
from app.modules.albums.use_cases.photo_ports import StorageError
from tests.modules.albums.use_cases.photo_fakes import (
    CLEANED,
    JPEG,
    NOT_AN_IMAGE,
    PNG,
)
from tests.modules.albums.use_cases.photo_scene import Photos

# ─── Subir (HU-17) ─────────────────────────────────────────────────────────


def test_el_editor_sube_y_queda_con_archivo_y_miniatura(photos: Photos) -> None:
    view = photos.upload(photos.editor, PNG, day=None)

    photo = view.photo
    assert (photo.width_px, photo.height_px) == (600, 800)
    assert photo.taken_on.value == date(2026, 3, 1)
    assert photo.taken_on.precision is DatePrecision.MONTH
    assert view.uploader is not None and view.uploader.first_name == "Ana"
    stored = photos.storage.files[photo.file_key][0]
    assert (stored.data, stored.content_type) == (PNG + CLEANED, "image/png")
    assert photo.size_bytes == len(PNG + CLEANED)  # lo guardado, no lo subido
    assert photos.storage.files[photo.thumbnail_key][0].data == b"thumb:P"


def test_el_lector_no_sube(photos: Photos) -> None:
    with pytest.raises(AlbumPermissionDeniedError):
        photos.upload(photos.viewer)
    assert photos.storage.files == {}


def test_un_album_ajeno_es_404(photos: Photos) -> None:
    stranger = photos.scene.kit.people.register("x@ejemplo.pe")
    with pytest.raises(AlbumNotFoundError):
        photos.upload(stranger)


def test_rechaza_lo_que_no_es_foto_aunque_diga_jpg(photos: Photos) -> None:
    with pytest.raises(UnsupportedPhotoTypeError):
        photos.upload(data=NOT_AN_IMAGE)
    assert photos.storage.files == {}


def test_rechaza_mas_de_5_mb(photos: Photos) -> None:
    with pytest.raises(PhotoTooLargeError):
        photos.upload(data=JPEG + b"x" * MAX_PHOTO_BYTES)


def test_rechaza_una_fecha_futura(photos: Photos) -> None:
    tomorrow = photos.scene.kit.now.date() + timedelta(days=1)
    with pytest.raises(InvalidPhotoDateError):
        photos.upload(year=tomorrow.year, month=tomorrow.month, day=tomorrow.day)


def test_si_la_base_falla_borra_los_archivos_ya_subidos(photos: Photos) -> None:
    photos.gateway.failing_add = True
    with pytest.raises(RuntimeError):
        photos.upload()
    assert photos.storage.files == {}


def test_si_s3_falla_no_guarda_la_fila(photos: Photos) -> None:
    photos.storage.failing = True
    with pytest.raises(StorageError):
        photos.upload()
    assert photos.gateway.photos == {}


def test_si_falla_la_miniatura_borra_el_original_ya_subido(
    photos: Photos, monkeypatch: pytest.MonkeyPatch
) -> None:
    storage = photos.storage
    real_put = storage.put

    def put(key: str, data: bytes, content_type: str) -> None:
        if key.endswith("-thumb.jpg"):
            raise StorageError(key)
        real_put(key, data, content_type)

    monkeypatch.setattr(storage, "put", put)

    with pytest.raises(StorageError):
        photos.upload()
    assert storage.files == {}
    assert photos.gateway.photos == {}


# ─── Listar y ver (HU-18) ──────────────────────────────────────────────────


def test_lista_en_el_orden_de_llegada(photos: Photos) -> None:
    # D104: la fecha de la foto no ordena; la primera subida va primero.
    march = photos.upload(month=3).photo.id
    may = photos.upload(month=5).photo.id
    january = photos.upload(month=1).photo.id

    page = photos.list_case.execute(photos.viewer, photos.album, None)

    assert [v.photo.id for v in page.items] == [march, may, january]
    assert page.next_cursor is None


def test_pagina_de_a_30(photos: Photos) -> None:
    kit = photos.scene.kit
    for minute in range(PHOTOS_PAGE_SIZE + 2):
        kit.now = kit.now.replace(minute=minute)
        photos.upload()

    first = photos.list_case.execute(photos.owner, photos.album, None)
    second = photos.list_case.execute(photos.owner, photos.album, first.next_cursor)

    assert len(first.items) == PHOTOS_PAGE_SIZE
    assert len(second.items) == 2
    assert second.next_cursor is None


def test_la_pagina_siguiente_sigue_aunque_borren_la_foto_del_cursor(
    photos: Photos,
) -> None:
    kit = photos.scene.kit
    for minute in range(PHOTOS_PAGE_SIZE + 2):
        kit.now = kit.now.replace(minute=minute)
        photos.upload()
    first = photos.list_case.execute(photos.owner, photos.album, None)
    assert first.next_cursor is not None
    photos.delete_case.execute(photos.owner, photos.album, first.items[-1].photo.id)

    second = photos.list_case.execute(photos.owner, photos.album, first.next_cursor)

    assert len(second.items) == 2


def test_cualquier_miembro_ve_el_archivo_y_la_miniatura(photos: Photos) -> None:
    photo = photos.upload().photo

    full = photos.file_case.execute(photos.viewer, photos.album, photo.id)
    thumb = photos.file_case.execute(
        photos.viewer, photos.album, photo.id, thumbnail=True
    )

    assert (full.data, full.content_type) == (JPEG + CLEANED, "image/jpeg")
    assert thumb.data == b"thumb:J"


def test_una_foto_de_otro_album_es_404(photos: Photos) -> None:
    photo = photos.upload().photo
    photos.gateway.photos[photo.id] = replace(photo, album_id=uuid.uuid4())
    with pytest.raises(PhotoNotFoundError):
        photos.file_case.execute(photos.owner, photos.album, photo.id)


def test_quien_salio_del_album_ya_no_ve_nada(photos: Photos) -> None:
    photo = photos.upload().photo
    del photos.scene.kit.albums.members[(photos.album, photos.viewer)]
    with pytest.raises(AlbumNotFoundError):
        photos.file_case.execute(photos.viewer, photos.album, photo.id)
    with pytest.raises(AlbumNotFoundError):
        photos.list_case.execute(photos.viewer, photos.album, None)


# ─── Borrar (HU-19) ────────────────────────────────────────────────────────


def test_el_editor_borra_la_suya_y_sus_archivos(photos: Photos) -> None:
    photo = photos.upload(photos.editor).photo

    photos.delete_case.execute(photos.editor, photos.album, photo.id)

    assert photos.gateway.photos == {}
    assert photos.storage.files == {}


def test_el_editor_no_borra_la_de_otro_pero_el_dueno_si(photos: Photos) -> None:
    photo = photos.upload(photos.editor).photo
    other = photos.scene.join("eva@ejemplo.pe", AlbumRole.EDITOR, "Eva")

    with pytest.raises(AlbumPermissionDeniedError):
        photos.delete_case.execute(other, photos.album, photo.id)
    photos.delete_case.execute(photos.owner, photos.album, photo.id)
    assert photos.gateway.photos == {}


def test_el_lector_no_borra(photos: Photos) -> None:
    photo = photos.upload().photo
    with pytest.raises(AlbumPermissionDeniedError):
        photos.delete_case.execute(photos.viewer, photos.album, photo.id)


def test_si_s3_falla_al_borrar_la_foto_igual_se_borra(photos: Photos) -> None:
    photo = photos.upload().photo
    commits = photos.uow.commits
    photos.storage.failing = True

    photos.delete_case.execute(photos.owner, photos.album, photo.id)

    assert photos.gateway.photos == {}
    assert photos.uow.commits == commits + 1


def test_borrar_una_que_no_existe_es_404(photos: Photos) -> None:
    with pytest.raises(PhotoNotFoundError):
        photos.delete_case.execute(photos.owner, photos.album, uuid.uuid4())
