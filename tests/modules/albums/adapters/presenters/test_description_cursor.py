"""El cursor de los textos sueltos ida y vuelta, y los que no dio la API."""

import base64
import uuid
from datetime import UTC, datetime

import pytest

from app.modules.albums.adapters.presenters.description_cursor import (
    decode_description_cursor,
    encode_description_cursor,
)
from app.modules.albums.entities.errors import InvalidCursorError
from app.modules.albums.use_cases.description_ports import DescriptionCursor


def _text(raw: str) -> str:
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def test_ida_y_vuelta() -> None:
    cursor = DescriptionCursor(
        datetime(2026, 12, 27, 10, 5, 3, 123456, UTC), uuid.uuid4()
    )

    assert decode_description_cursor(encode_description_cursor(cursor)) == cursor


def test_sin_cursor() -> None:
    assert encode_description_cursor(None) is None
    assert decode_description_cursor(None) is None


@pytest.mark.parametrize(
    "text",
    [
        "no-es-base64-!!",
        _text("solo-una-parte"),
        _text(f"2026-12-27T10:00:00|{uuid.uuid4()}"),  # sin zona horaria
        _text("2026-12-27T10:00:00+00:00|no-es-un-uuid"),
        _text(f"ayer|{uuid.uuid4()}"),
    ],
)
def test_rechaza_lo_que_no_dio_la_api(text: str) -> None:
    with pytest.raises(InvalidCursorError):
        decode_description_cursor(text)
