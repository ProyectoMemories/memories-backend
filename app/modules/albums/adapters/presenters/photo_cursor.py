"""El cursor de la lista de fotos como texto opaco para la app (D98).

La app solo lo devuelve tal cual; adentro van el orden del álbum (RN-87) y la
fecha, el momento en que se subió, el id y la posición de la última foto de la
página.
"""

import base64
import binascii
import uuid
from datetime import date, datetime

from app.modules.albums.entities.album import PhotoOrder
from app.modules.albums.entities.errors import InvalidCursorError
from app.modules.albums.use_cases.photo_ports import PhotoCursor

_SEPARATOR = "|"
_MAX_POSITION = 2**31 - 1  # photo.position es integer


def encode_cursor(cursor: PhotoCursor | None) -> str | None:
    if cursor is None:
        return None
    raw = _SEPARATOR.join(
        (
            cursor.order.value,
            cursor.taken_on.isoformat(),
            cursor.created_at.isoformat(),
            str(cursor.photo_id),
            str(cursor.position),
        )
    )
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_cursor(text: str | None) -> PhotoCursor | None:
    if text is None:
        return None
    try:
        padded = text + "=" * (-len(text) % 4)
        raw = base64.urlsafe_b64decode(padded.encode()).decode()
        order, taken_on, created_at, photo_id, position = raw.split(_SEPARATOR)
        moment = datetime.fromisoformat(created_at)
        if moment.tzinfo is None:
            raise ValueError("sin zona horaria")
        if not 1 <= int(position) <= _MAX_POSITION:
            raise ValueError("posición fuera de rango")
        return PhotoCursor(
            PhotoOrder(order),
            date.fromisoformat(taken_on),
            moment,
            uuid.UUID(photo_id),
            int(position),
        )
    except (ValueError, binascii.Error, UnicodeDecodeError) as error:
        raise InvalidCursorError from error
