"""Reparte los elementos del libro en páginas: una por foto, con los textos
que la siguen en el orden elegido (RN-93, Pb1 de M1b)."""

from collections.abc import Sequence

from app.modules.memories.use_cases.page_ports import (
    BookEntry,
    PageContent,
    PagePhoto,
)


def book_entries(contents: Sequence[PageContent]) -> list[BookEntry]:
    """Cada foto abre una entrada con su texto propio; los textos sueltos que
    siguen se suman a ella. Los que van antes de la primera foto entran en la
    primera, después de su texto propio. Sin fotos, una entrada por texto."""
    if all(content.photo is None for content in contents):
        return [BookEntry(None, (c.text,)) for c in contents if c.text]
    leading: list[str] = []
    groups: list[tuple[PagePhoto, list[str]]] = []
    for content in contents:
        if content.photo is not None:
            groups.append((content.photo, [content.text] if content.text else []))
            if len(groups) == 1:
                groups[0][1].extend(leading)
        elif content.text:
            (groups[-1][1] if groups else leading).append(content.text)
    return [BookEntry(photo, tuple(texts)) for photo, texts in groups]
