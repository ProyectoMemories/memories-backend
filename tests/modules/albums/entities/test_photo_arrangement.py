"""Quién ordena las fotos a mano y qué listas valen (RN-88, D103)."""

import uuid

import pytest

from app.modules.albums.entities.album import AlbumRole, PhotoOrder
from app.modules.albums.entities.errors import (
    InvalidPhotoOrderError,
    PhotoOrderOutdatedError,
)
from app.modules.albums.entities.photo_arrangement import (
    can_arrange_photos,
    check_arrangement,
)

A, B, C = (uuid.uuid4() for _ in range(3))


@pytest.mark.parametrize("order", PhotoOrder)
def test_quien_puede_ordenar_en_cada_modo(order: PhotoOrder) -> None:
    assert can_arrange_photos(AlbumRole.OWNER, order)
    assert can_arrange_photos(AlbumRole.EDITOR, order) is (order is PhotoOrder.CUSTOM)
    assert not can_arrange_photos(AlbumRole.VIEWER, order)


def test_vale_la_misma_lista_en_otro_orden() -> None:
    check_arrangement([A, B, C], [C, A, B])


@pytest.mark.parametrize("wanted", [[A, B], [A, B, C, uuid.uuid4()], []])
def test_faltan_o_sobran_fotos(wanted: list[uuid.UUID]) -> None:
    with pytest.raises(PhotoOrderOutdatedError):
        check_arrangement([A, B, C], wanted)


def test_una_foto_repetida() -> None:
    with pytest.raises(InvalidPhotoOrderError):
        check_arrangement([A, B, C], [A, B, C, B])
