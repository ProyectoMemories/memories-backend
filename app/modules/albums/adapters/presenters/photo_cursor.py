"""El cursor de la lista de fotos como texto opaco para la app (D98).

La app solo lo devuelve tal cual; adentro van la versión del orden del álbum
(D104) y la posición de la última foto de la página.
"""

import base64
import binascii

from app.modules.albums.entities.errors import InvalidCursorError
from app.modules.albums.use_cases.photo_ports import PhotoCursor

_SEPARATOR = "|"
_MAX_INT = 2**31 - 1  # photo.position y album.order_version son integer


def encode_cursor(cursor: PhotoCursor | None) -> str | None:
    if cursor is None:
        return None
    raw = _SEPARATOR.join((str(cursor.order_version), str(cursor.position)))
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_cursor(text: str | None) -> PhotoCursor | None:
    if text is None:
        return None
    try:
        padded = text + "=" * (-len(text) % 4)
        raw = base64.urlsafe_b64decode(padded.encode()).decode()
        version, position = (int(part) for part in raw.split(_SEPARATOR))
        if not 0 <= version <= _MAX_INT:
            raise ValueError("versión fuera de rango")
        if not 1 <= position <= _MAX_INT:
            raise ValueError("posición fuera de rango")
        return PhotoCursor(version, position)
    except (ValueError, binascii.Error, UnicodeDecodeError) as error:
        raise InvalidCursorError from error
