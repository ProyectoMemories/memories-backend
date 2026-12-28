"""El cursor de la lista de textos sueltos como texto opaco para la app.

Adentro van la fecha y el id del último texto de la página (P3 de A5).
"""

import base64
import binascii
import uuid
from datetime import datetime

from app.modules.albums.entities.errors import InvalidCursorError
from app.modules.albums.use_cases.description_ports import DescriptionCursor

_SEPARATOR = "|"


def encode_description_cursor(cursor: DescriptionCursor | None) -> str | None:
    if cursor is None:
        return None
    raw = _SEPARATOR.join((cursor.created_at.isoformat(), str(cursor.id)))
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_description_cursor(text: str | None) -> DescriptionCursor | None:
    if text is None:
        return None
    try:
        padded = text + "=" * (-len(text) % 4)
        raw = base64.urlsafe_b64decode(padded.encode()).decode()
        moment, description_id = raw.split(_SEPARATOR)
        created_at = datetime.fromisoformat(moment)
        if created_at.tzinfo is None:
            raise ValueError("sin zona horaria")
        return DescriptionCursor(created_at, uuid.UUID(description_id))
    except (ValueError, binascii.Error, UnicodeDecodeError) as error:
        raise InvalidCursorError from error
