"""Reglas de las fotos (RN-38, RN-54, RN-55, RN-62, RN-81)."""

import uuid
from datetime import UTC, date, datetime

import pytest

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    InvalidPhotoDateError,
    PhotoTooLargeError,
)
from app.modules.albums.entities.photo import (
    MAX_PHOTO_BYTES,
    ImageFacts,
    Photo,
    PhotoDate,
    PhotoType,
    can_upload_photos,
    cover_upload_key,
)

TODAY = date(2026, 12, 15)
NOW = datetime(2026, 12, 15, 12, tzinfo=UTC)
ALBUM = uuid.uuid4()
ANA = uuid.uuid4()
LUIS = uuid.uuid4()


def _photo(size_bytes: int = 1000, uploaded_by: uuid.UUID = ANA) -> Photo:
    return Photo.create(
        album_id=ALBUM,
        uploaded_by=uploaded_by,
        facts=ImageFacts(PhotoType.JPEG, 800, 600),
        size_bytes=size_bytes,
        taken_on=PhotoDate.of(2026, 3, None, TODAY),
        now=NOW,
    )


def test_sin_dia_guarda_el_1_y_dice_que_no_se_conoce() -> None:
    taken = PhotoDate.of(2026, 3, None, TODAY)
    assert taken == PhotoDate(date(2026, 3, 1), day_known=False)


def test_con_dia_lo_guarda_aunque_sea_el_1() -> None:
    assert PhotoDate.of(2026, 1, 1, TODAY) == PhotoDate(date(2026, 1, 1), True)


@pytest.mark.parametrize(
    ("year", "month", "day"),
    [
        (2026, 13, None),
        (2026, 0, None),
        (2026, 2, 30),
        (2025, 4, 31),
        (2026, 12, 16),  # mañana
        (2027, 1, None),  # el año que viene
        (0, 5, None),
    ],
)
def test_rechaza_fechas_invalidas_o_futuras(
    year: int, month: int, day: int | None
) -> None:
    with pytest.raises(InvalidPhotoDateError):
        PhotoDate.of(year, month, day, TODAY)


def test_el_mes_en_curso_sin_dia_vale() -> None:
    assert PhotoDate.of(2026, 12, None, TODAY).value == date(2026, 12, 1)


def test_crear_arma_claves_propias_del_album() -> None:
    photo = _photo()
    assert photo.file_key == f"albums/{ALBUM}/photos/{photo.id}"
    assert photo.thumbnail_key == f"{photo.file_key}-thumb.jpg"
    assert photo.keys == (photo.file_key, photo.thumbnail_key)


def test_mas_de_5_mb_no_se_crea() -> None:
    _photo(size_bytes=MAX_PHOTO_BYTES)
    with pytest.raises(PhotoTooLargeError):
        _photo(size_bytes=MAX_PHOTO_BYTES + 1)


@pytest.mark.parametrize(
    ("user", "role", "allowed"),
    [
        (LUIS, AlbumRole.OWNER, True),
        (ANA, AlbumRole.EDITOR, True),
        (LUIS, AlbumRole.EDITOR, False),
        (ANA, AlbumRole.VIEWER, False),
    ],
)
def test_borra_el_dueno_o_quien_la_subio_si_es_editor(
    user: uuid.UUID, role: AlbumRole, allowed: bool
) -> None:
    assert _photo().can_be_deleted_by(user, role) is allowed


def test_la_foto_de_una_cuenta_eliminada_solo_la_borra_el_dueno() -> None:
    orphan = Photo(**{**_photo().__dict__, "uploaded_by": None})
    assert orphan.can_be_deleted_by(LUIS, AlbumRole.OWNER)
    assert not orphan.can_be_deleted_by(LUIS, AlbumRole.EDITOR)


def test_suben_el_dueno_y_los_editores() -> None:
    assert can_upload_photos(AlbumRole.OWNER)
    assert can_upload_photos(AlbumRole.EDITOR)
    assert not can_upload_photos(AlbumRole.VIEWER)


def test_cada_portada_subida_tiene_clave_nueva() -> None:
    first, second = cover_upload_key(ALBUM), cover_upload_key(ALBUM)
    assert first.startswith(f"albums/{ALBUM}/cover/")
    assert first != second
