"""book_entries: cómo se reparten los textos entre las fotos del libro (RN-95)."""

from app.modules.memories.use_cases.book_entries import book_entries
from app.modules.memories.use_cases.page_ports import (
    BookEntry,
    PageContent,
    PagePhoto,
)

_BEACH = PagePhoto(b"playa")
_HILL = PagePhoto(b"cerro")
_SQUARE = PagePhoto(b"plaza")


def _loose(text: str) -> PageContent:
    return PageContent(None, text)


def test_una_foto_sola_es_una_entrada_sin_textos() -> None:
    assert book_entries([PageContent(_BEACH, None)]) == [BookEntry(_BEACH, ())]


def test_dos_fotos_y_dos_textos_llevan_uno_cada_una() -> None:
    # Los textos vienen juntos después de la segunda foto: igual se reparten.
    entries = book_entries(
        [
            PageContent(_BEACH, None),
            PageContent(_HILL, None),
            _loose("Uno"),
            _loose("Dos"),
        ]
    )

    assert entries == [BookEntry(_BEACH, ("Uno",)), BookEntry(_HILL, ("Dos",))]


def test_con_tres_textos_la_primera_foto_lleva_uno_mas() -> None:
    entries = book_entries(
        [
            _loose("Uno"),
            PageContent(_BEACH, None),
            _loose("Dos"),
            _loose("Tres"),
            PageContent(_HILL, None),
        ]
    )

    assert entries == [
        BookEntry(_BEACH, ("Uno", "Dos")),
        BookEntry(_HILL, ("Tres",)),
    ]


def test_las_fotos_que_sobran_quedan_al_final_sin_texto() -> None:
    entries = book_entries(
        [
            PageContent(_BEACH, None),
            PageContent(_HILL, None),
            PageContent(_SQUARE, None),
            _loose("Uno"),
            _loose("Dos"),
        ]
    )

    assert entries == [
        BookEntry(_BEACH, ("Uno",)),
        BookEntry(_HILL, ("Dos",)),
        BookEntry(_SQUARE, ()),
    ]


def test_el_texto_propio_de_la_foto_va_antes_de_los_sueltos() -> None:
    entries = book_entries(
        [
            _loose("Suelto"),
            PageContent(_BEACH, "La de la foto"),
            PageContent(_HILL, "La del cerro"),
        ]
    )

    assert entries == [
        BookEntry(_BEACH, ("La de la foto", "Suelto")),
        BookEntry(_HILL, ("La del cerro",)),
    ]


def test_sin_fotos_cada_texto_es_su_entrada() -> None:
    entries = book_entries([_loose("Uno"), _loose("Dos")])

    assert entries == [BookEntry(None, ("Uno",)), BookEntry(None, ("Dos",))]
