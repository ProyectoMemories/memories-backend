"""Imágenes pequeñas de verdad, hechas con Pillow, para los tests de A4a."""

import io

from PIL import Image, ImageCms

_ORIENTATION_TAG = 0x0112
_MAKE_TAG = 0x010F
_XMP = b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><gps>-13.16,-72.54</gps></x:xmpmeta>'
GPS_IFD = 0x8825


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


def camera_photo(image_format: str = "JPEG", orientation: int = 6) -> bytes:
    """Una foto como la de un celular: marca, GPS, orientación, XMP y perfil de
    color (RN-86)."""
    exif = Image.Exif()
    exif[_ORIENTATION_TAG] = orientation
    exif[_MAKE_TAG] = "MarcaDeTelefono"
    exif.get_ifd(GPS_IFD).update({1: "S", 2: (13.0, 9.0, 47.0)})
    image = Image.new("RGB", (64, 48), "red")
    output = io.BytesIO()
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    image.save(output, image_format, exif=exif, icc_profile=icc, xmp=_XMP)
    return output.getvalue()
