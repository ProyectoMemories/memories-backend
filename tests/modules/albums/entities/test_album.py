"""Reglas de la entidad Album (RN-20 a RN-22, RN-25, RN-36, RN-63)."""

import uuid
from datetime import UTC, date, datetime

import pytest

from app.modules.albums.entities.album import (
    Album,
    AlbumDates,
    BaseCategory,
    Category,
)
from app.modules.albums.entities.errors import InvalidAlbumError

NOW = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)
TRAVEL = Category.of_base(BaseCategory.TRAVEL)


def _album(**changes: object) -> Album:
    data: dict[str, object] = {
        "owner_id": uuid.uuid4(),
        "name": "Viaje a Cusco",
        "category": TRAVEL,
        "description": None,
        "dates": AlbumDates(),
        "now": NOW,
    }
    data.update(changes)
    return Album.create(**data)  # type: ignore[arg-type]


def _code(error: pytest.ExceptionInfo[InvalidAlbumError]) -> str:
    return error.value.code


def test_crea_con_el_nombre_sin_espacios_y_las_fechas_de_ahora() -> None:
    album = _album(name="  Viaje a Cusco  ")

    assert album.name == "Viaje a Cusco"
    assert album.created_at == album.updated_at == NOW


@pytest.mark.parametrize("name", ["", "   ", "x" * 101])
def test_rechaza_un_nombre_vacio_o_largo(name: str) -> None:
    with pytest.raises(InvalidAlbumError) as error:
        _album(name=name)
    assert _code(error) == "invalid_album_name"


def test_acepta_un_nombre_de_100_caracteres() -> None:
    assert len(_album(name="x" * 100).name) == 100


def test_categoria_personalizada_sin_espacios() -> None:
    assert Category.of_custom("  Mascotas ").custom == "Mascotas"


@pytest.mark.parametrize("custom", ["", "  ", "x" * 51])
def test_rechaza_una_categoria_personalizada_vacia_o_larga(custom: str) -> None:
    with pytest.raises(InvalidAlbumError) as error:
        Category.of_custom(custom)
    assert _code(error) == "invalid_album_category"


@pytest.mark.parametrize(
    ("base", "custom"), [(None, None), (BaseCategory.FAMILY, "Mascotas")]
)
def test_exactamente_una_categoria(
    base: BaseCategory | None, custom: str | None
) -> None:
    with pytest.raises(InvalidAlbumError) as error:
        Category(base=base, custom=custom)
    assert _code(error) == "invalid_album_category"


def test_descripcion_vacia_queda_como_none_y_se_guarda_tal_cual() -> None:
    assert _album(description="   ").description is None
    assert _album(description=" Con la promo ").description == " Con la promo "


def test_descripcion_hasta_500() -> None:
    assert _album(description="x" * 500).description == "x" * 500
    with pytest.raises(InvalidAlbumError) as error:
        _album(description="x" * 501)
    assert _code(error) == "invalid_album_description"


def test_fecha_unica_y_rango() -> None:
    single = AlbumDates.of(date(2026, 7, 20), None)
    ranged = AlbumDates.of(date(2026, 7, 20), date(2026, 7, 27))

    assert (single.start, single.end) == (date(2026, 7, 20), None)
    assert (ranged.start, ranged.end) == (date(2026, 7, 20), date(2026, 7, 27))


def test_inicio_igual_a_fin_es_fecha_unica() -> None:
    dates = AlbumDates.of(date(2026, 7, 20), date(2026, 7, 20))

    assert dates.end is None


@pytest.mark.parametrize(
    ("start", "end"),
    [(None, date(2026, 7, 20)), (date(2026, 7, 20), date(2026, 7, 19))],
)
def test_rechaza_fin_sin_inicio_o_antes_del_inicio(
    start: date | None, end: date
) -> None:
    with pytest.raises(InvalidAlbumError) as error:
        AlbumDates.of(start, end)
    assert _code(error) == "invalid_album_dates"


def test_editar_aplica_las_mismas_reglas_y_conserva_id_y_dueno() -> None:
    album = _album()

    edited = album.edit(
        name=" Cusco 2026 ",
        category=Category.of_custom("Promo"),
        description=None,
        dates=AlbumDates.of(date(2026, 7, 20), None),
    )

    assert (edited.id, edited.owner_id) == (album.id, album.owner_id)
    assert edited.name == "Cusco 2026"
    assert edited.category.custom == "Promo"
    assert edited.dates.start == date(2026, 7, 20)
    with pytest.raises(InvalidAlbumError):
        album.edit(name="", category=TRAVEL, description=None, dates=AlbumDates())
