"""El cursor de la lista de recuerdos como texto opaco para la app.

Adentro van la fecha y el id del último recuerdo de la página (P6).
"""

import base64
import binascii
import uuid
from datetime import datetime

from app.modules.memories.entities.errors import InvalidMemoryCursorError
from app.modules.memories.use_cases.ports import MemoryCursor

_SEPARATOR = "|"


def encode_memory_cursor(cursor: MemoryCursor | None) -> str | None:
    if cursor is None:
        return None
    raw = _SEPARATOR.join((cursor.generated_at.isoformat(), str(cursor.id)))
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_memory_cursor(text: str | None) -> MemoryCursor | None:
    if text is None:
        return None
    try:
        padded = text + "=" * (-len(text) % 4)
        raw = base64.urlsafe_b64decode(padded.encode()).decode()
        moment, memory_id = raw.split(_SEPARATOR)
        generated_at = datetime.fromisoformat(moment)
        if generated_at.tzinfo is None:
            raise ValueError("sin zona horaria")
        return MemoryCursor(generated_at, uuid.UUID(memory_id))
    except (ValueError, binascii.Error, UnicodeDecodeError) as error:
        raise InvalidMemoryCursorError from error
