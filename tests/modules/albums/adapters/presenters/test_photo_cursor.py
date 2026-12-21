"""El cursor de la lista de fotos como texto opaco (D98, D104)."""

import base64

import pytest

from app.modules.albums.adapters.presenters.photo_cursor import (
    decode_cursor,
    encode_cursor,
)
from app.modules.albums.entities.errors import InvalidCursorError
from app.modules.albums.use_cases.photo_ports import PhotoCursor


@pytest.mark.parametrize(
    "cursor", [PhotoCursor(0, 1), PhotoCursor(2_147_483_647, 2_147_483_647)]
)
def test_ida_y_vuelta(cursor: PhotoCursor) -> None:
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
        _b64("1|ayer"),
        _b64("1|2|3"),
        _b64("solo-una"),
        _b64("-1|1"),
        _b64("0|0"),
        _b64(f"0|{10**20}"),
        _b64(f"{10**20}|1"),
        "%%%",
    ],
)
def test_un_cursor_inventado_se_rechaza(text: str) -> None:
    with pytest.raises(InvalidCursorError):
        decode_cursor(text)
