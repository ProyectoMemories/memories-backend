"""Los textos de las páginas del libro con Pillow (RN-93, Pb2 a Pb4 de M1b):
dónde caben bajo la foto y cómo siguen en otra página si no caben."""

import threading
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.modules.memories.adapters.services.page_layout import (
    INK,
    PHOTO_HEIGHTS,
    TEXT_ALONE_BOX,
    Box,
    photo_with_text_boxes,
)
from app.modules.memories.adapters.services.text_pages import (
    TextBlock,
    fit,
    lines_that_fit,
)

_FONT = Path(__file__).parent / "fonts" / "NunitoSans-Regular.ttf"  # Pb4
# Cada hilo arma con sus propias fuentes: FreeType no promete que una misma
# fuente se pueda usar desde dos hilos a la vez.
_FONTS = threading.local()


def boxes_for(text: str) -> tuple[Box, Box]:
    """La foto más alta con la que entra todo el texto (Pb2); si no entra
    con ninguna, la más alta y lo que sobra sigue en otra página."""
    for height in PHOTO_HEIGHTS:
        photo_box, text_box = photo_with_text_boxes(height)
        block = fit(text, text_box.width, text_box.height, measure)
        if len(block.lines) <= lines_that_fit(block, text_box.height):
            return photo_box, text_box
    return photo_with_text_boxes(PHOTO_HEIGHTS[0])


def text_pages(
    first: Image.Image, text: str, box: Box, new_page: Callable[[], Image.Image]
) -> list[Image.Image]:
    """El texto en [box] de [first] y, lo que no cabe, en páginas nuevas de
    solo texto, sin repetir la foto."""
    block = fit(text, box.width, box.height, measure)
    taken = lines_that_fit(block, box.height)
    _draw_lines(first, TextBlock(_trim_blank(block.lines[:taken]), block.size), box)
    pages = [first]
    rest = _trim_blank(block.lines[taken:])
    per_page = lines_that_fit(block, TEXT_ALONE_BOX.height)
    for start in range(0, len(rest), per_page):
        lines = _trim_blank(rest[start : start + per_page])
        if lines:
            page = new_page()
            _draw_lines(page, TextBlock(lines, block.size), TEXT_ALONE_BOX)
            pages.append(page)
    return pages


def measure(text: str, size: int) -> float:
    return _font(size).getlength(text)


def _trim_blank(lines: list[str]) -> list[str]:
    """Sin las líneas en blanco de los bordes: la que separa dos textos no
    abre ni cierra una página."""
    start, end = 0, len(lines)
    while start < end and not lines[start]:
        start += 1
    while end > start and not lines[end - 1]:
        end -= 1
    return lines[start:end]


def _draw_lines(page: Image.Image, block: TextBlock, box: Box) -> None:
    """Las líneas centradas, a lo ancho y a lo alto del recuadro."""
    draw = ImageDraw.Draw(page)
    font = _font(block.size)
    top = box.top + (box.height - block.line_height * len(block.lines)) // 2
    center = box.left + box.width // 2
    for index, line in enumerate(block.lines):
        baseline_middle = top + index * block.line_height + block.line_height // 2
        draw.text((center, baseline_middle), line, font=font, fill=INK, anchor="mm")


def _font(size: int) -> ImageFont.FreeTypeFont:
    fonts: dict[int, ImageFont.FreeTypeFont] = _FONTS.__dict__.setdefault("by_size", {})
    if size not in fonts:
        fonts[size] = ImageFont.truetype(str(_FONT), size)
    return fonts[size]
