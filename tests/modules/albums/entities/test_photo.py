"""Reglas de las fotos (RN-38, RN-54, RN-55, RN-62, RN-81, RN-83, RN-84)."""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    InvalidLocationError,
    InvalidPhotoDateError,
    PhotoTooLargeError,
)
from app.modules.albums.entities.photo import (
    MAX_PHOTO_BYTES,
    DatePrecision,
    ImageFacts,
    Photo,
    PhotoDate,
    PhotoLocation,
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


def test_sin_dia_guarda_el_1_y_el_nivel_mes() -> None:
    taken = PhotoDate.of(2026, 3, None, TODAY)
    assert taken == PhotoDate(date(2026, 3, 1), DatePrecision.MONTH)


def test_con_dia_lo_guarda_aunque_sea_el_1() -> None:
    taken = PhotoDate.of(2026, 1, 1, TODAY)
    assert taken == PhotoDate(date(2026, 1, 1), DatePrecision.DAY)


def test_solo_el_anio_guarda_el_1_de_enero() -> None:
    # RN-85 (D102): el año basta.
    taken = PhotoDate.of(2024, None, None, TODAY)
    assert taken == PhotoDate(date(2024, 1, 1), DatePrecision.YEAR)


@pytest.mark.parametrize(
    ("year", "month", "day"),
    [
        (2026, 13, None),
        (2026, 0, None),
        (2026, 2, 30),
        (2025, 4, 31),
        (2026, 12, 16),  # mañana
        (2027, 1, None),  # el año que viene
        (2027, None, None),  # el año que viene, solo el año
        (1899, None, None),  # antes de 1900
        (None, 5, None),  # mes sin año
        (None, None, None),  # sin fecha (D102)
        (2024, None, 5),  # día sin mes
    ],
)
def test_rechaza_fechas_invalidas_o_futuras(
    year: int | None, month: int | None, day: int | None
) -> None:
    with pytest.raises(InvalidPhotoDateError):
        PhotoDate.of(year, month, day, TODAY)


def test_el_mes_y_el_anio_en_curso_valen() -> None:
    assert PhotoDate.of(2026, 12, None, TODAY).value == date(2026, 12, 1)
    assert PhotoDate.of(2026, None, None, TODAY).value == date(2026, 1, 1)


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
def test_borra_o_cambia_el_dueno_o_quien_la_subio_si_es_editor(
    user: uuid.UUID, role: AlbumRole, allowed: bool
) -> None:
    assert _photo().can_be_changed_by(user, role) is allowed


def test_la_foto_de_una_cuenta_eliminada_solo_la_toca_el_dueno() -> None:
    orphan = Photo(**{**_photo().__dict__, "uploaded_by": None})
    assert orphan.can_be_changed_by(LUIS, AlbumRole.OWNER)
    assert not orphan.can_be_changed_by(LUIS, AlbumRole.EDITOR)


def test_suben_el_dueno_y_los_editores() -> None:
    assert can_upload_photos(AlbumRole.OWNER)
    assert can_upload_photos(AlbumRole.EDITOR)
    assert not can_upload_photos(AlbumRole.VIEWER)


def test_cada_portada_subida_tiene_clave_nueva() -> None:
    first, second = cover_upload_key(ALBUM), cover_upload_key(ALBUM)
    assert first.startswith(f"albums/{ALBUM}/cover/")
    assert first != second


# ─── Lugar (A4b, RN-35, RN-84) ─────────────────────────────────────────────


def test_el_lugar_guarda_el_nombre_sin_espacios_y_6_decimales() -> None:
    place = PhotoLocation.of("  Machu Picchu, Cusco ", -13.16322149, -72.5449757)
    assert place == PhotoLocation(
        "Machu Picchu, Cusco", Decimal("-13.163221"), Decimal("-72.544976")
    )


def test_los_bordes_del_mapa_valen() -> None:
    place = PhotoLocation.of("x" * 150, 90, -180)
    assert (place.latitude, place.longitude) == (Decimal(90), Decimal(-180))


@pytest.mark.parametrize(
    ("name", "latitude", "longitude"),
    [
        ("", 0, 0),
        ("   ", 0, 0),
        ("x" * 151, 0, 0),
        ("Lima", 90.000001, 0),
        ("Lima", -91, 0),
        ("Lima", 0, 180.5),
        ("Lima", float("nan"), 0),
        ("Lima", 0, float("inf")),
    ],
)
def test_rechaza_un_lugar_invalido(
    name: str, latitude: float, longitude: float
) -> None:
    with pytest.raises(InvalidLocationError):
        PhotoLocation.of(name, latitude, longitude)


def test_sin_ninguna_parte_no_hay_lugar() -> None:
    assert PhotoLocation.from_parts(None, None, None) is None


@pytest.mark.parametrize(
    "parts",
    [("Lima", None, None), (None, -12.0, -77.0), ("Lima", -12.0, None)],
)
def test_un_lugar_a_medias_se_rechaza(
    parts: tuple[str | None, float | None, float | None],
) -> None:
    with pytest.raises(InvalidLocationError):
        PhotoLocation.from_parts(*parts)


def test_crear_con_lugar_lo_guarda() -> None:
    place = PhotoLocation.of("Lima", -12.0464, -77.0428)
    photo = Photo.create(
        album_id=ALBUM,
        uploaded_by=ANA,
        facts=ImageFacts(PhotoType.JPEG, 800, 600),
        size_bytes=1000,
        taken_on=PhotoDate.of(2026, 3, None, TODAY),
        now=NOW,
        location=place,
    )
    assert photo.location == place
    assert _photo().location is None
