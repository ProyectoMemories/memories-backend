"""El cursor de los textos sueltos ida y vuelta, y los que no dio la API."""

import base64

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
    cursor = DescriptionCursor(order_version=3, position=31)

    assert decode_description_cursor(encode_description_cursor(cursor)) == cursor


def test_sin_cursor() -> None:
    assert encode_description_cursor(None) is None
    assert decode_description_cursor(None) is None


@pytest.mark.parametrize(
    "text",
    [
        "no-es-base64-!!",
        _text("solo-una-parte"),
        _text("2026-12-27T10:00:00+00:00|1"),  # el cursor de antes de A5b
        _text("0|0"),  # la posición empieza en 1
        _text("-1|5"),
        _text(f"0|{2**31}"),
    ],
)
def test_rechaza_lo_que_no_dio_la_api(text: str) -> None:
    with pytest.raises(InvalidCursorError):
        decode_description_cursor(text)
