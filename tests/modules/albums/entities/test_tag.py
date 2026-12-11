"""Reglas de las etiquetas (RN-41, RN-72, RN-73, RN-75)."""

import unicodedata
import uuid

import pytest

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import InvalidTagError, TooManyTagsError
from app.modules.albums.entities.tag import (
    ALBUM_TAG_LIMIT,
    AlbumTag,
    TagName,
    can_add_tags,
    check_room_for,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("cusco", "cusco"),
        ("#Cusco", "cusco"),
        ("  #VIAJE_2026  ", "viaje_2026"),
        ("Perú", "perú"),
        ("ÑANDÚ", "ñandú"),
        ("x" * 50, "x" * 50),
        ("#" + "x" * 50, "x" * 50),
    ],
)
def test_normaliza_la_etiqueta(text: str, expected: str) -> None:
    # RN-41, RN-73: sin '#', sin espacios a los lados y en minúsculas.
    assert TagName.parse(text).value == expected


def test_una_tilde_combinada_cuenta_como_la_letra_con_tilde() -> None:
    decomposed = unicodedata.normalize("NFD", "Perú")
    assert decomposed != "Perú"
    assert TagName.parse(decomposed) == TagName.parse("perú")


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "#",
        "##cusco",
        "x" * 51,
        "con espacio",
        "con-guion",
        "a.b",
        "🌄",
        "cusco!",
    ],
)
def test_rechaza_etiquetas_invalidas(text: str) -> None:
    with pytest.raises(InvalidTagError):
        TagName.parse(text)


def test_puede_poner_etiquetas_el_dueno_y_el_editor() -> None:
    # RN-05
    assert can_add_tags(AlbumRole.OWNER)
    assert can_add_tags(AlbumRole.EDITOR)
    assert not can_add_tags(AlbumRole.VIEWER)


def test_quien_puede_quitar_una_etiqueta() -> None:
    # RN-72: el dueño, todas; el editor, solo las suyas; el lector, ninguna.
    me = uuid.uuid4()
    mine = AlbumTag(TagName.parse("mia"), added_by=me)
    theirs = AlbumTag(TagName.parse("ajena"), added_by=uuid.uuid4())
    orphan = AlbumTag(TagName.parse("huerfana"), added_by=None)

    assert all(t.can_remove(AlbumRole.OWNER, me) for t in (mine, theirs, orphan))
    assert mine.can_remove(AlbumRole.EDITOR, me)
    assert not theirs.can_remove(AlbumRole.EDITOR, me)
    assert not orphan.can_remove(AlbumRole.EDITOR, me)
    assert not mine.can_remove(AlbumRole.VIEWER, me)


def _tags(count: int) -> list[AlbumTag]:
    return [AlbumTag(TagName.parse(f"t{n}"), added_by=None) for n in range(count)]


def test_el_tope_es_de_10_etiquetas() -> None:
    # RN-75
    assert ALBUM_TAG_LIMIT == 10


def test_con_9_cabe_una_mas() -> None:
    check_room_for(_tags(9), TagName.parse("nueva"))


def test_con_10_no_cabe_una_nueva() -> None:
    with pytest.raises(TooManyTagsError):
        check_room_for(_tags(10), TagName.parse("nueva"))


def test_con_10_repetir_una_que_ya_esta_no_cuenta() -> None:
    check_room_for(_tags(10), TagName.parse("#T3"))
