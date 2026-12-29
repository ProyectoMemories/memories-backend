"""Reparte un texto en líneas que caben en un recuadro (RN-93).

Se prueba de 44 px hacia abajo; si ni con 30 px cabe, lo que sobra sigue en
otra página.
"""

from collections.abc import Callable
from dataclasses import dataclass

LARGEST_SIZE = 44
SMALLEST_SIZE = 30
SIZE_STEP = 2
LINE_SPACING = 1.35

Measure = Callable[[str, int], float]  # ancho del texto con ese tamaño


@dataclass(frozen=True)
class TextBlock:
    lines: list[str]
    size: int

    @property
    def line_height(self) -> int:
        return round(self.size * LINE_SPACING)


def fit(text: str, width: int, height: int, measure: Measure) -> TextBlock:
    """El tamaño más grande con que todo el texto cabe; si no cabe con el
    mínimo, el bloque lleva todas las líneas y quien lo dibuja pasa las que
    sobran a otra página."""
    for size in range(LARGEST_SIZE, SMALLEST_SIZE - 1, -SIZE_STEP):
        block = TextBlock(wrap(text, size, width, measure), size)
        if len(block.lines) <= lines_that_fit(block, height):
            return block
    return TextBlock(wrap(text, SMALLEST_SIZE, width, measure), SMALLEST_SIZE)


def lines_that_fit(block: TextBlock, height: int) -> int:
    return max(1, height // block.line_height)


def wrap(text: str, size: int, width: int, measure: Measure) -> list[str]:
    """Respeta los saltos de línea del texto y corta por palabras; una
    palabra más ancha que el recuadro se corta por letras."""
    lines: list[str] = []
    for paragraph in text.split("\n"):
        lines.extend(_wrap_paragraph(paragraph, size, width, measure))
    return lines


def _wrap_paragraph(
    paragraph: str, size: int, width: int, measure: Measure
) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in paragraph.split():
        candidate = f"{current} {word}" if current else word
        if measure(candidate, size) <= width:
            current = candidate
            continue
        if current:
            lines.append(current)
        pieces = _break_word(word, size, width, measure)
        lines.extend(pieces[:-1])
        current = pieces[-1]
    lines.append(current)
    return lines


def _break_word(word: str, size: int, width: int, measure: Measure) -> list[str]:
    pieces = [""]
    for letter in word:
        if pieces[-1] and measure(pieces[-1] + letter, size) > width:
            pieces.append("")
        pieces[-1] += letter
    return pieces
