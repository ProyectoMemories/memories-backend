"""El cursor de la lista de fotos como texto opaco (D98)."""

import base64
import uuid
from datetime import UTC, date, datetime

import pytest

from app.modules.albums.adapters.presenters.photo_cursor import (
    decode_cursor,
    encode_cursor,
)
from app.modules.albums.entities.album import PhotoOrder
from app.modules.albums.entities.errors import InvalidCursorError
from app.modules.albums.use_cases.photo_ports import PhotoCursor


def test_ida_y_vuelta_sin_perder_los_microsegundos() -> None:
    cursor = PhotoCursor(
        PhotoOrder.UPLOADED_DESC,
        date(2025, 3, 1),
        datetime(2026, 12, 15, 15, 0, 1, 123456, UTC),
        uuid.uuid4(),
        2_147_483_647,
    )

    text = encode_cursor(cursor)

    assert text is not None and "=" not in text
    assert len(text) <= 200  # tope del parámetro cursor en la API
    assert decode_cursor(text) == cursor
    assert encode_cursor(None) is None
    assert decode_cursor(None) is None


def _b64(raw: str) -> str:
    return base64.urlsafe_b64encode(raw.encode()).decode()


@pytest.mark.parametrize(
    "text",
    [
        "no-es-mio",
        _b64("custom|2025-03-01|ayer|x|1"),
        _b64(f"custom|2025-03-01|2026-12-15T15:00:00|{uuid.uuid4()}|1"),  # sin zona
        _b64("solo-dos|partes"),
        _b64(f"al-azar|2025-03-01|2026-12-15T15:00:00+00:00|{uuid.uuid4()}|1"),
        _b64(f"custom|2025-03-01|2026-12-15T15:00:00+00:00|{uuid.uuid4()}|0"),
        _b64(f"custom|2025-03-01|2026-12-15T15:00:00+00:00|{uuid.uuid4()}|{10**20}"),
        "%%%",
    ],
)
def test_un_cursor_inventado_se_rechaza(text: str) -> None:
    with pytest.raises(InvalidCursorError):
        decode_cursor(text)
