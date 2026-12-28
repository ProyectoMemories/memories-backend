"""Arma las páginas del recuerdo con Pillow (P2, RN-92). Cumple PageRenderer.

Las fotos llegan ya limpias (RN-86); las páginas se guardan como JPEG nuevos,
sin EXIF ni XMP, y con los colores pasados a sRGB.
"""

import io
import threading
from collections.abc import Sequence
from pathlib import Path

from PIL import Image, ImageCms, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError

from app.modules.memories.adapters.services.page_layout import (
    BACKGROUND,
    FRAME,
    FRAME_BOX,
    INK,
    PAGE_HEIGHT,
    PAGE_WIDTH,
    PHOTO_ALONE_BOX,
    PHOTO_WITH_TEXT_BOX,
    TEXT_ALONE_BOX,
    TEXT_UNDER_PHOTO_BOX,
    Box,
    collage_cells,
)
from app.modules.memories.adapters.services.text_pages import (
    TextBlock,
    fit,
    lines_that_fit,
)
from app.modules.memories.use_cases.page_ports import (
    PageContent,
    PagePhoto,
    RenderedPage,
    UnreadablePhotoError,
)

PAGE_QUALITY = 85
THUMBNAIL_WIDTH = 480  # como las miniaturas de las fotos (D98)
THUMBNAIL_QUALITY = 80
_FONT = Path(__file__).parent / "fonts" / "Fraunces-MediumItalic.ttf"
_SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
# Una foto rota, enorme o con un perfil de color que no se puede convertir
# (por ejemplo, uno en gris o CMYK, que RN-86 conserva).
_UNREADABLE = (
    UnidentifiedImageError,
    Image.DecompressionBombError,
    ImageCms.PyCMSError,
    OSError,
    ValueError,
)
# Cada hilo arma con sus propias fuentes: FreeType no promete que una misma
# fuente se pueda usar desde dos hilos a la vez.
_FONTS = threading.local()


class PillowPageRenderer:
    def collage(self, photos: Sequence[PagePhoto]) -> RenderedPage:
        page = _blank_page()
        for photo, cell in zip(photos, collage_cells(len(photos)), strict=True):
            _paste_photo(page, photo, cell)
        return _encode(page)

    def book(self, contents: Sequence[PageContent]) -> list[RenderedPage]:
        pages: list[Image.Image] = []
        for content in contents:
            pages.extend(_book_pages(content))
        return [_encode(page) for page in pages]


def _book_pages(content: PageContent) -> list[Image.Image]:
    """Una página por elemento, más las que necesite el texto que no cupo."""
    first = _framed_page()
    text = content.text or None
    if content.photo is None:  # un texto suelto (el elemento siempre tiene algo)
        return _text_pages(first, f"“{text or ''}”", TEXT_ALONE_BOX)
    if text is None:
        _paste_photo(first, content.photo, PHOTO_ALONE_BOX)
        return [first]
    _paste_photo(first, content.photo, PHOTO_WITH_TEXT_BOX)
    return _text_pages(first, text, TEXT_UNDER_PHOTO_BOX)


def _text_pages(first: Image.Image, text: str, box: Box) -> list[Image.Image]:
    block = fit(text, box.width, box.height, _measure)
    taken = lines_that_fit(block, box.height)
    _draw_lines(first, TextBlock(block.lines[:taken], block.size), box)
    pages = [first]
    rest = block.lines[taken:]
    per_page = lines_that_fit(block, TEXT_ALONE_BOX.height)
    for start in range(0, len(rest), per_page):
        page = _framed_page()
        lines = rest[start : start + per_page]
        _draw_lines(page, TextBlock(lines, block.size), TEXT_ALONE_BOX)
        pages.append(page)
    return pages


def _draw_lines(page: Image.Image, block: TextBlock, box: Box) -> None:
    """Las líneas centradas, a lo ancho y a lo alto del recuadro."""
    draw = ImageDraw.Draw(page)
    font = _font(block.size)
    top = box.top + (box.height - block.line_height * len(block.lines)) // 2
    center = box.left + box.width // 2
    for index, line in enumerate(block.lines):
        baseline_middle = top + index * block.line_height + block.line_height // 2
        draw.text((center, baseline_middle), line, font=font, fill=INK, anchor="mm")


def _paste_photo(page: Image.Image, photo: PagePhoto, box: Box) -> None:
    """La foto recortada al centro para llenar su recuadro."""
    try:
        with Image.open(io.BytesIO(photo.data)) as image:
            filled = ImageOps.fit(
                _in_srgb(image), (box.width, box.height), Image.Resampling.LANCZOS
            )
    except _UNREADABLE as error:
        raise UnreadablePhotoError from error
    page.paste(filled, (box.left, box.top))


def _in_srgb(image: Image.Image) -> Image.Image:
    """RGB en sRGB: un PNG transparente va sobre el marco y una foto con
    otro perfil de color (Display P3 de algunos teléfonos) se convierte."""
    icc = image.info.get("icc_profile")
    if image.mode in ("RGBA", "LA", "P", "PA"):
        rgba = image.convert("RGBA")
        flat = Image.new("RGB", rgba.size, FRAME)
        flat.paste(rgba, mask=rgba.getchannel("A"))
        image = flat
    elif image.mode != "RGB":
        image = image.convert("RGB")
    if not icc:
        return image
    source = ImageCms.ImageCmsProfile(io.BytesIO(icc))
    converted = ImageCms.profileToProfile(image, source, _SRGB, outputMode="RGB")
    return converted if converted is not None else image


def _blank_page() -> Image.Image:
    return Image.new("RGB", (PAGE_WIDTH, PAGE_HEIGHT), BACKGROUND)


def _framed_page() -> Image.Image:
    page = _blank_page()
    ImageDraw.Draw(page).rectangle(FRAME_BOX.corners, fill=FRAME)
    return page


def _encode(page: Image.Image) -> RenderedPage:
    thumbnail_height = round(PAGE_HEIGHT * THUMBNAIL_WIDTH / PAGE_WIDTH)
    small = page.resize((THUMBNAIL_WIDTH, thumbnail_height), Image.Resampling.LANCZOS)
    return RenderedPage(
        image=_jpeg(page, PAGE_QUALITY), thumbnail=_jpeg(small, THUMBNAIL_QUALITY)
    )


def _jpeg(image: Image.Image, quality: int) -> bytes:
    output = io.BytesIO()
    image.save(output, "JPEG", quality=quality, optimize=True)
    return output.getvalue()


def _font(size: int) -> ImageFont.FreeTypeFont:
    fonts: dict[int, ImageFont.FreeTypeFont] = _FONTS.__dict__.setdefault("by_size", {})
    if size not in fonts:
        fonts[size] = ImageFont.truetype(str(_FONT), size)
    return fonts[size]


def _measure(text: str, size: int) -> float:
    return _font(size).getlength(text)
