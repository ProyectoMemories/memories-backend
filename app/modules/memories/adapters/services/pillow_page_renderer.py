"""Arma las páginas del recuerdo con Pillow (P2, RN-95). Cumple PageRenderer.

Las fotos llegan ya limpias (RN-86); las páginas se guardan como JPEG nuevos,
sin EXIF ni XMP, y con los colores pasados a sRGB.
"""

import io
from collections.abc import Sequence

from PIL import Image, ImageCms, ImageDraw, ImageOps, UnidentifiedImageError

from app.modules.memories.adapters.services.page_layout import (
    BACKGROUND,
    FRAME,
    FRAME_BOX,
    PAGE_HEIGHT,
    PAGE_WIDTH,
    PHOTO_ALONE_BOX,
    TEXT_ALONE_BOX,
    Box,
    collage_cells,
)
from app.modules.memories.adapters.services.pillow_book_text import (
    boxes_for,
    text_pages,
)
from app.modules.memories.use_cases.page_ports import (
    BookEntry,
    PagePhoto,
    RenderedPage,
    UnreadablePhotoError,
)

PAGE_QUALITY = 85
THUMBNAIL_WIDTH = 480  # como las miniaturas de las fotos (D98)
THUMBNAIL_QUALITY = 80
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


class PillowPageRenderer:
    def collage(self, photos: Sequence[PagePhoto]) -> RenderedPage:
        page = _blank_page()
        for photo, cell in zip(photos, collage_cells(len(photos)), strict=True):
            _paste_photo(page, photo, cell)
        return _encode(page)

    def book(self, entries: Sequence[BookEntry]) -> list[RenderedPage]:
        pages: list[Image.Image] = []
        for entry in entries:
            pages.extend(_book_pages(entry))
        return [_encode(page) for page in pages]


def _book_pages(entry: BookEntry) -> list[Image.Image]:
    """Una página por entrada, más las que necesiten los textos que no
    cupieron. Varios textos van separados por una línea en blanco (Pb3)."""
    first = _framed_page()
    text = "\n\n".join(entry.texts)
    if entry.photo is None:  # un libro sin fotos: un texto por página
        return text_pages(first, f"“{text}”", TEXT_ALONE_BOX, _framed_page)
    if not text:
        _paste_photo(first, entry.photo, PHOTO_ALONE_BOX)
        return [first]
    photo_box, text_box = boxes_for(text)
    _paste_photo(first, entry.photo, photo_box)
    return text_pages(first, text, text_box, _framed_page)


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
