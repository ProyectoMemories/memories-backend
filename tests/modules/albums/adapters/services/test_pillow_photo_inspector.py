"""PillowPhotoInspector con imágenes reales (RN-37, RN-39, D98)."""

import io

import pytest
from PIL import Image

from app.modules.albums.adapters.services.pillow_photo_inspector import (
    MAX_PIXELS,
    THUMBNAIL_SIDE,
    PillowPhotoInspector,
)
from app.modules.albums.entities.errors import UnsupportedPhotoTypeError
from app.modules.albums.entities.photo import ImageFacts, PhotoType
from tests.modules.albums.adapters.services.images import (
    GPS_IFD,
    camera_photo,
    image_bytes,
)

inspector = PillowPhotoInspector()
_ORIENTATION_TAG = 0x0112


@pytest.mark.parametrize(
    ("image_format", "expected"),
    [("JPEG", PhotoType.JPEG), ("PNG", PhotoType.PNG), ("WEBP", PhotoType.WEBP)],
)
def test_reconoce_el_tipo_real_y_el_tamano(
    image_format: str, expected: PhotoType
) -> None:
    facts = inspector.inspect(image_bytes(image_format))
    assert facts == ImageFacts(expected, 64, 48)


@pytest.mark.parametrize(
    "data",
    [
        image_bytes("GIF"),
        image_bytes("BMP"),
        b"hola, soy un texto con nombre de foto.jpg",
        image_bytes("JPEG")[:200],  # cortada a la mitad
        b"",
    ],
    ids=["gif", "bmp", "texto", "jpeg-cortado", "vacio"],
)
def test_rechaza_lo_que_no_es_jpeg_png_ni_webp(data: bytes) -> None:
    with pytest.raises(UnsupportedPhotoTypeError):
        inspector.inspect(data)


def test_un_jpeg_con_varias_imagenes_de_un_android_es_jpeg() -> None:
    # Modo retrato o Ultra HDR: un JPEG con otra imagen dentro (Pillow: MPO).
    output = io.BytesIO()
    first, depth = Image.new("RGB", (64, 48), "red"), Image.new("RGB", (32, 24))
    first.save(output, "MPO", save_all=True, append_images=[depth])
    data = output.getvalue()
    assert data[:3] == b"\xff\xd8\xff"

    assert inspector.inspect(data) == ImageFacts(PhotoType.JPEG, 64, 48)
    assert inspector.thumbnail(data)[:2] == b"\xff\xd8"


def test_una_foto_girada_por_exif_da_el_tamano_como_se_ve() -> None:
    # Orientación 6: el teléfono la guardó acostada y se muestra de pie.
    facts = inspector.inspect(image_bytes("JPEG", (64, 48), orientation=6))
    assert (facts.width_px, facts.height_px) == (48, 64)


def test_rechaza_una_imagen_con_demasiados_pixeles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.modules.albums.adapters.services.pillow_photo_inspector.MAX_PIXELS",
        64 * 48 - 1,
    )
    with pytest.raises(UnsupportedPhotoTypeError):
        inspector.inspect(image_bytes("PNG"))
    assert MAX_PIXELS == 50_000_000


def _open(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    image.load()
    return image


def test_la_miniatura_es_jpeg_de_lado_largo_480() -> None:
    thumb = _open(inspector.thumbnail(image_bytes("PNG", (1200, 900))))
    assert thumb.format == "JPEG"
    assert thumb.size == (THUMBNAIL_SIDE, 360)


def test_la_miniatura_de_una_foto_chica_no_se_agranda() -> None:
    assert _open(inspector.thumbnail(image_bytes("WEBP"))).size == (64, 48)


def test_la_miniatura_sale_girada_y_un_png_transparente_va_sobre_blanco() -> None:
    rotated = _open(inspector.thumbnail(image_bytes("JPEG", orientation=6)))
    assert rotated.size == (48, 64)

    clear = _open(inspector.thumbnail(image_bytes("PNG", mode="RGBA")))
    red, green, blue = clear.getpixel((10, 10))  # type: ignore[misc]
    assert min(red, green, blue) > 240


# ─── Quitar los datos de la cámara (RN-86, P5 de A4d) ──────────────────────


@pytest.mark.parametrize("image_format", ["JPEG", "PNG", "WEBP"])
def test_limpiar_quita_gps_marca_y_xmp_y_deja_la_foto_derecha(
    image_format: str,
) -> None:
    original = camera_photo(image_format)
    assert GPS_IFD in _open(original).getexif()  # el test parte de una foto con GPS

    clean = inspector.clean(original)

    image = _open(clean)
    assert image.format == image_format
    assert len(image.getexif()) == 0
    assert "xmp" not in image.info and b"xmpmeta" not in clean
    assert b"MarcaDeTelefono" not in clean
    assert image.size == (48, 64)  # la orientación ya se aplicó
    assert inspector.inspect(clean) == inspector.inspect(original)


@pytest.mark.parametrize("image_format", ["JPEG", "PNG", "WEBP"])
def test_limpiar_conserva_el_perfil_de_color(image_format: str) -> None:
    clean = _open(inspector.clean(camera_photo(image_format)))
    assert clean.info.get("icc_profile")


def test_limpiar_un_png_transparente_lo_deja_transparente() -> None:
    clean = _open(inspector.clean(image_bytes("PNG", mode="RGBA")))
    assert clean.mode == "RGBA"
    assert clean.getpixel((10, 10))[3] == 0  # type: ignore[index]
