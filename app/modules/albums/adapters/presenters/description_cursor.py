"""El cursor de la lista de textos sueltos como texto opaco para la app.

Adentro van la versión del orden de los textos del álbum y la posición del
último texto de la página (Pt3 de A5b), como el de las fotos.
"""

import base64
import binascii

from app.modules.albums.entities.errors import InvalidCursorError
from app.modules.albums.use_cases.description_ports import DescriptionCursor

_SEPARATOR = "|"
_MAX_INT = 2**31 - 1  # description.position y album.text_order_version son integer


def encode_description_cursor(cursor: DescriptionCursor | None) -> str | None:
    if cursor is None:
        return None
    raw = _SEPARATOR.join((str(cursor.order_version), str(cursor.position)))
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_description_cursor(text: str | None) -> DescriptionCursor | None:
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
        return DescriptionCursor(version, position)
    except (ValueError, binascii.Error, UnicodeDecodeError) as error:
        raise InvalidCursorError from error
