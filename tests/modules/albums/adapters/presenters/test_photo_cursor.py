"""El cursor de la lista de fotos como texto opaco (D98)."""

import base64
import uuid
from datetime import UTC, date, datetime

import pytest

from app.modules.albums.adapters.presenters.photo_cursor import (
    decode_cursor,
    encode_cursor,
)
from app.modules.albums.entities.errors import InvalidCursorError
from app.modules.albums.use_cases.photo_ports import PhotoCursor


def test_ida_y_vuelta_sin_perder_los_microsegundos() -> None:
    cursor = PhotoCursor(
        date(2025, 3, 1), datetime(2026, 12, 15, 15, 0, 1, 123456, UTC), uuid.uuid4()
    )

    text = encode_cursor(cursor)

    assert text is not None and "=" not in text
    assert decode_cursor(text) == cursor
    assert encode_cursor(None) is None
    assert decode_cursor(None) is None


def _b64(raw: str) -> str:
    return base64.urlsafe_b64encode(raw.encode()).decode()


@pytest.mark.parametrize(
    "text",
    [
        "no-es-mio",
        _b64("2025-03-01|ayer|x"),
        _b64(f"2025-03-01|2026-12-15T15:00:00|{uuid.uuid4()}"),  # sin zona
        _b64("solo-dos|partes"),
        "%%%",
    ],
)
def test_un_cursor_inventado_se_rechaza(text: str) -> None:
    with pytest.raises(InvalidCursorError):
        decode_cursor(text)
