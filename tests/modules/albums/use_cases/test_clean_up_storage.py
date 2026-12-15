"""Limpieza de archivos sin foto ni portada (A4a, HU-21, D97, D98)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.modules.albums.use_cases.clean_up_storage import CleanUpStorage
from app.modules.albums.use_cases.photo_ports import StorageError, StoredFile
from tests.modules.albums.use_cases.photo_scene import Photos

NOW = datetime(2026, 12, 15, 15, 0, tzinfo=UTC)
TWO_HOURS_AGO = NOW - timedelta(hours=2)
FILE = StoredFile(b"x", "image/jpeg")


def _cleanup(photos: Photos) -> CleanUpStorage:
    return CleanUpStorage(photos.gateway, photos.storage, lambda: NOW)


def _age_all(photos: Photos) -> None:
    for key, (stored, _) in photos.storage.files.items():
        photos.storage.files[key] = (stored, TWO_HOURS_AGO)


def test_borra_solo_lo_viejo_que_no_es_de_una_foto_ni_portada(photos: Photos) -> None:
    kept = photos.upload().photo
    _age_all(photos)
    cover_key = "albums/a/cover/1"
    photos.gateway.cover_keys.add(cover_key)
    files = photos.storage.files
    files[cover_key] = (FILE, TWO_HOURS_AGO)
    files["albums/a/photos/huerfana"] = (FILE, TWO_HOURS_AGO)
    files["albums/a/photos/huerfana-thumb.jpg"] = (FILE, TWO_HOURS_AGO)
    files["albums/a/photos/recien-subida"] = (FILE, NOW - timedelta(minutes=5))
    files["otra-carpeta/vieja"] = (FILE, TWO_HOURS_AGO)

    assert _cleanup(photos).execute() == 2

    assert set(files) == {
        *kept.keys,
        cover_key,
        "albums/a/photos/recien-subida",  # quizá su fila todavía no llega
        "otra-carpeta/vieja",  # fuera de albums/: no es de las fotos
    }


def test_sin_huerfanos_no_borra_nada(photos: Photos) -> None:
    photos.upload()
    _age_all(photos)

    assert _cleanup(photos).execute() == 0
    assert len(photos.storage.files) == 2


def test_va_por_tandas_de_mil(photos: Photos) -> None:
    for number in range(2500):
        photos.storage.files[f"albums/a/photos/{number}"] = (FILE, TWO_HOURS_AGO)

    assert _cleanup(photos).execute() == 2500
    assert photos.storage.files == {}


def test_si_s3_falla_lo_avisa(photos: Photos) -> None:
    photos.storage.failing = True

    with pytest.raises(StorageError):
        _cleanup(photos).execute()
