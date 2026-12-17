"""Revisa las imágenes con Pillow (RN-37, RN-39, D98) y les quita los datos
de la cámara (RN-86).

El tipo sale del contenido del archivo, nunca del nombre ni de lo que dice
el cliente. El ancho y el alto son los de la foto ya girada según su EXIF,
como se ve en el teléfono.
"""

import io
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError

from app.modules.albums.entities.errors import (
    PhotoTooLargeError,
    UnsupportedPhotoTypeError,
)
from app.modules.albums.entities.photo import MAX_PHOTO_BYTES, ImageFacts, PhotoType

THUMBNAIL_SIDE = 480  # D98 (P2)
THUMBNAIL_QUALITY = 80
# Al volver a guardar un JPEG o un WebP con pérdida sin datos de la cámara
# (P5 de A4d): casi igual a la original; si así pasa de 5 MB, se baja un poco.
CLEAN_QUALITIES = (95, 90, 85)
# Una foto del teléfono comprimida tiene ~4 MP (RN-38). Más de 50 MP en 5 MB
# es casi seguro una "bomba de descompresión": se rechaza sin abrirla.
MAX_PIXELS = 50_000_000

_TYPES = {
    "JPEG": PhotoType.JPEG,
    # Un JPEG con varias imágenes dentro (fotos en modo retrato o Ultra HDR de
    # algunos Android): Pillow lo llama MPO, pero es un JPEG (RN-37).
    "MPO": PhotoType.JPEG,
    "PNG": PhotoType.PNG,
    "WEBP": PhotoType.WEBP,
}
# Orientaciones EXIF que giran la foto 90°: ancho y alto se intercambian.
_ROTATED = {5, 6, 7, 8}
_ORIENTATION_TAG = 0x0112


class PillowPhotoInspector:
    """Cumple PhotoInspector."""

    def inspect(self, data: bytes) -> ImageFacts:
        with _open(data) as image:
            photo_type = _TYPES.get(image.format or "")
            if photo_type is None:
                raise UnsupportedPhotoTypeError
            width, height = image.size
            if image.getexif().get(_ORIENTATION_TAG) in _ROTATED:
                width, height = height, width
            return ImageFacts(photo_type, width, height)

    def clean(self, data: bytes) -> bytes:
        """La misma foto, derecha, sin EXIF ni XMP (GPS, marca, fecha): solo
        quedan el perfil de color y la transparencia (RN-86, D59)."""
        with _open(data) as image:
            image_format = _clean_format(image.format)
            icc = image.info.get("icc_profile")
            bare = ImageOps.exif_transpose(image).copy()  # conserva la paleta
            # Sin `info` no se escriben exif, xmp ni textos al guardar.
            bare.info = {
                key: bare.info[key] for key in ("transparency",) if key in bare.info
            }
            lossless = image_format == "PNG" or _is_lossless_webp(data)
            for quality in (None,) if lossless else CLEAN_QUALITIES:
                output = _save_bare(bare, image_format, quality, icc)
                if len(output) <= MAX_PHOTO_BYTES:
                    return output
            raise PhotoTooLargeError

    def thumbnail(self, data: bytes) -> bytes:
        with _open(data) as image:
            upright = ImageOps.exif_transpose(image)
            upright.thumbnail((THUMBNAIL_SIDE, THUMBNAIL_SIDE))
            output = io.BytesIO()
            _on_white(upright).save(
                output, "JPEG", quality=THUMBNAIL_QUALITY, optimize=True
            )
            return output.getvalue()


def _open(data: bytes) -> Image.Image:
    """Abre y decodifica la imagen completa: un archivo cortado o falso falla
    aquí, no después."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(data))
            if image.width * image.height > MAX_PIXELS:
                raise UnsupportedPhotoTypeError
            image.load()
    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        SyntaxError,  # Pillow lo lanza con algunos PNG rotos
    ) as error:
        raise UnsupportedPhotoTypeError from error
    return image


def _clean_format(image_format: str | None) -> str:
    """El formato en que se guarda: un JPEG con varias imágenes (MPO) queda
    como JPEG simple."""
    if image_format == "MPO":
        return "JPEG"
    if image_format not in _TYPES:
        raise UnsupportedPhotoTypeError
    return image_format


def _is_lossless_webp(data: bytes) -> bool:
    """Si el WebP es sin pérdida (su imagen va en un bloque VP8L)."""
    if data[8:12] != b"WEBP":
        return False
    offset = 12
    while offset + 8 <= len(data):
        chunk = data[offset : offset + 4]
        if chunk in (b"VP8L", b"VP8 "):
            return chunk == b"VP8L"
        size = int.from_bytes(data[offset + 4 : offset + 8], "little")
        offset += 8 + size + (size & 1)
    return False


def _save_bare(
    image: Image.Image, image_format: str, quality: int | None, icc: bytes | None
) -> bytes:
    """`quality` None: sin pérdida (PNG, o un WebP que ya lo era)."""
    output = io.BytesIO()
    options: dict[str, object] = {}
    if icc:
        options["icc_profile"] = icc
    if image_format == "PNG":
        options["optimize"] = True
    elif quality is None:
        options["lossless"] = True
    else:
        options["quality"] = quality
    image.save(output, image_format, **options)
    return output.getvalue()


def _on_white(image: Image.Image) -> Image.Image:
    """JPEG no tiene transparencia: un PNG transparente va sobre blanco."""
    if image.mode in ("RGBA", "LA", "P"):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")
