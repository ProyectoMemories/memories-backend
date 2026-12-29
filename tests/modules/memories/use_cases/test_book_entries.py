"""book_entries: cómo se reparten los textos entre las fotos del libro (RN-93)."""

from app.modules.memories.use_cases.book_entries import book_entries
from app.modules.memories.use_cases.page_ports import (
    BookEntry,
    PageContent,
    PagePhoto,
)

_BEACH = PagePhoto(b"playa")
_HILL = PagePhoto(b"cerro")


def test_una_foto_sola_es_una_entrada_sin_textos() -> None:
    assert book_entries([PageContent(_BEACH, None)]) == [BookEntry(_BEACH, ())]


def test_los_textos_van_con_la_foto_que_tienen_antes() -> None:
    entries = book_entries(
        [
            PageContent(_BEACH, "La de la foto"),
            PageContent(None, "Uno"),
            PageContent(None, "Dos"),
            PageContent(_HILL, None),
            PageContent(None, "Tres"),
        ]
    )

    assert entries == [
        BookEntry(_BEACH, ("La de la foto", "Uno", "Dos")),
        BookEntry(_HILL, ("Tres",)),
    ]


def test_los_textos_antes_de_la_primera_foto_van_con_ella() -> None:
    entries = book_entries(
        [
            PageContent(None, "Antes"),
            PageContent(_BEACH, "La de la foto"),
            PageContent(None, "Después"),
            PageContent(_HILL, None),
        ]
    )

    assert entries == [
        BookEntry(_BEACH, ("La de la foto", "Antes", "Después")),
        BookEntry(_HILL, ()),
    ]


def test_sin_fotos_cada_texto_es_su_entrada() -> None:
    entries = book_entries([PageContent(None, "Uno"), PageContent(None, "Dos")])

    assert entries == [BookEntry(None, ("Uno",)), BookEntry(None, ("Dos",))]
