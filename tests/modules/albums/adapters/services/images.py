"""Imágenes pequeñas de verdad, hechas con Pillow, para los tests de A4a."""

import io

from PIL import Image

_ORIENTATION_TAG = 0x0112


def image_bytes(
    image_format: str,
    size: tuple[int, int] = (64, 48),
    mode: str = "RGB",
    orientation: int | None = None,
) -> bytes:
    image = Image.new(mode, size, "red" if mode == "RGB" else (255, 0, 0, 0))
    output = io.BytesIO()
    if orientation is None:
        image.save(output, image_format)
    else:
        exif = Image.Exif()
        exif[_ORIENTATION_TAG] = orientation
        image.save(output, image_format, exif=exif)
    return output.getvalue()
