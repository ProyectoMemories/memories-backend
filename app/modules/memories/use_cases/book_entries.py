"""Reparte los elementos del libro en páginas: una por foto, con los textos
sueltos repartidos en proporción entre las fotos (RN-95, Pb1 de M1b, D110)."""

from collections.abc import Sequence

from app.modules.memories.use_cases.page_ports import (
    BookEntry,
    PageContent,
    PagePhoto,
)


def book_entries(contents: Sequence[PageContent]) -> list[BookEntry]:
    """Una entrada por foto, en su orden, con su texto propio primero. Los
    textos sueltos, en su orden, se reparten lo más parejo posible: con F
    fotos y T textos, cada foto lleva T // F y las primeras T % F, uno más.
    Dónde estaban los textos entre las fotos no importa. Sin fotos, una
    entrada por texto."""
    photos: list[tuple[PagePhoto, str | None]] = [
        (c.photo, c.text) for c in contents if c.photo is not None
    ]
    loose = [c.text for c in contents if c.photo is None and c.text]
    if not photos:
        return [BookEntry(None, (text,)) for text in loose]
    share, extra = divmod(len(loose), len(photos))
    entries: list[BookEntry] = []
    start = 0
    for index, (photo, text) in enumerate(photos):
        end = start + share + (1 if index < extra else 0)
        own = (text,) if text else ()
        entries.append(BookEntry(photo, own + tuple(loose[start:end])))
        start = end
    return entries
