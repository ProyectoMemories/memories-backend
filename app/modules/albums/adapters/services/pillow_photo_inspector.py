"""Revisa las imágenes con Pillow (RN-37, RN-39, D98).

El tipo sale del contenido del archivo, nunca del nombre ni de lo que dice
el cliente. El ancho y el alto son los de la foto ya girada según su EXIF,
como se ve en el teléfono.
"""

import io
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError

from app.modules.albums.entities.errors import UnsupportedPhotoTypeError
from app.modules.albums.entities.photo import ImageFacts, PhotoType

THUMBNAIL_SIDE = 480  # D98 (P2)
THUMBNAIL_QUALITY = 80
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


def _on_white(image: Image.Image) -> Image.Image:
    """JPEG no tiene transparencia: un PNG transparente va sobre blanco."""
    if image.mode in ("RGBA", "LA", "P"):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")
