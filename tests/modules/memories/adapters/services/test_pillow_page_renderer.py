"""PillowPageRenderer con imágenes reales (P2, RN-95)."""

import io
import time

import pytest
from PIL import Image, ImageCms

from app.modules.memories.adapters.services.page_layout import (
    PAGE_HEIGHT,
    PAGE_WIDTH,
    collage_cells,
)
from app.modules.memories.adapters.services.pillow_book_text import boxes_for
from app.modules.memories.adapters.services.pillow_page_renderer import (
    THUMBNAIL_WIDTH,
    PillowPageRenderer,
)
from app.modules.memories.use_cases.page_ports import (
    BookEntry,
    PagePhoto,
    RenderedPage,
    UnreadablePhotoError,
)

renderer = PillowPageRenderer()
_LONG_TEXT = ("Aquel verano en la casa de la abuela aprendimos a nadar. " * 36)[:2000]


def _photo(size: tuple[int, int] = (800, 600), mode: str = "RGB") -> PagePhoto:
    output = io.BytesIO()
    image = Image.new(mode, size, (200, 40, 40) if mode == "RGB" else (0, 0, 0, 0))
    if mode == "RGB":
        icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        image.save(output, "JPEG", icc_profile=icc)
    else:
        image.save(output, "PNG")
    return PagePhoto(output.getvalue())


def _open(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    image.load()
    return image


def _assert_page(page: RenderedPage) -> None:
    image = _open(page.image)
    assert image.format == "JPEG"
    assert image.size == (PAGE_WIDTH, PAGE_HEIGHT)
    assert not image.getexif()
    assert "xmp" not in image.info
    thumbnail = _open(page.thumbnail)
    assert thumbnail.size == (THUMBNAIL_WIDTH, 600)


@pytest.mark.parametrize("count", [1, 5, 10])
def test_el_collage_sale_de_1440_por_1800(count: int) -> None:
    page = renderer.collage([_photo() for _ in range(count)])
    _assert_page(page)


def test_las_celdas_del_collage_no_se_salen_ni_se_tocan() -> None:
    for count in range(1, 11):
        cells = collage_cells(count)
        assert len(cells) == count
        for cell in cells:
            left, top, right, bottom = cell.corners
            assert 0 < left < right < PAGE_WIDTH
            assert 0 < top < bottom < PAGE_HEIGHT


def test_la_foto_llena_su_celda() -> None:
    image = _open(renderer.collage([_photo()]).image)
    red, green, _ = image.getpixel((PAGE_WIDTH // 2, PAGE_HEIGHT // 2))  # type: ignore[misc]
    assert red > 150 and green < 100


def test_el_libro_da_una_pagina_por_entrada() -> None:
    pages = renderer.book(
        [
            BookEntry(_photo(), ("En la playa", "El agua fría", "Y el sol")),
            BookEntry(_photo((600, 900)), ()),
            BookEntry(_photo(mode="RGBA"), ()),  # PNG transparente
        ]
    )
    assert len(pages) == 3
    for page in pages:
        _assert_page(page)


def test_sin_fotos_cada_texto_va_en_su_pagina() -> None:
    pages = renderer.book(
        [BookEntry(None, ("Un día para no olvidar",)), BookEntry(None, ("Otro",))]
    )
    assert len(pages) == 2


def test_si_los_textos_no_caben_la_foto_se_achica() -> None:
    short_photo, _ = boxes_for("En la playa")
    long_photo, long_text = boxes_for(_LONG_TEXT[:1000])
    assert short_photo.height == 920
    assert long_photo.height < 920
    assert long_text.top == long_photo.top + long_photo.height + 48


def test_un_texto_de_2000_caracteres_bajo_la_foto_sigue_en_otra_pagina() -> None:
    with_photo = renderer.book([BookEntry(_photo(), (_LONG_TEXT,))])
    alone = renderer.book([BookEntry(None, (_LONG_TEXT,))])  # la página entera
    assert len(with_photo) == 2
    assert len(alone) == 1
    for page in with_photo + alone:
        _assert_page(page)


def test_una_foto_que_no_se_abre_es_unreadable_photo_error() -> None:
    with pytest.raises(UnreadablePhotoError):
        renderer.collage([PagePhoto(b"no es una imagen")])


def test_un_perfil_de_color_que_no_se_convierte_es_unreadable_photo_error() -> None:
    # Un perfil Lab, que no es de RGB: ImageCms no arma la conversión.
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("LAB")).tobytes()
    output = io.BytesIO()
    Image.new("L", (40, 30), 128).save(output, "JPEG", icc_profile=icc)
    with pytest.raises(UnreadablePhotoError):
        renderer.collage([PagePhoto(output.getvalue())])


def test_un_collage_de_10_fotos_grandes_tarda_menos_de_10_segundos() -> None:
    # Fotos como las de un teléfono comprimido (RN-38): unos 4 MP (design §7).
    photos = [_photo((2400, 1800)) for _ in range(10)]
    started = time.perf_counter()
    renderer.collage(photos)
    assert time.perf_counter() - started < 10
