"""Medidas de las páginas del recuerdo (P2 de la spec de memories).

Todo en píxeles de una página de 1440 × 1800 (4:5, como una foto vertical).
"""

from dataclasses import dataclass

PAGE_WIDTH = 1440
PAGE_HEIGHT = 1800
BORDER = 72  # borde de la página en el collage
GAP = 24  # espacio entre fotos del collage

BACKGROUND = "#F4ECDF"
FRAME = "#FFFBF4"
INK = "#3E3128"


@dataclass(frozen=True)
class Box:
    left: int
    top: int
    width: int
    height: int

    @property
    def corners(self) -> tuple[int, int, int, int]:
        return (self.left, self.top, self.left + self.width, self.top + self.height)


# Fotos por fila en cada plantilla del collage, de 1 a 10 fotos: filas
# parejas, con la fila más llena al medio para que se vea equilibrado.
_ROWS = {
    1: (1,),
    2: (1, 1),
    3: (1, 2),
    4: (2, 2),
    5: (2, 3),
    6: (2, 2, 2),
    7: (2, 3, 2),
    8: (3, 2, 3),
    9: (3, 3, 3),
    10: (3, 4, 3),
}

# Libro: el marco tipo polaroid y lo que va dentro.
FRAME_BOX = Box(120, 120, 1200, 1560)
PHOTO_ALONE_BOX = Box(168, 168, 1104, 1300)
# El texto solo usa el mismo ancho que el de abajo de la foto: así lo que
# sigue en otra página conserva sus líneas.
TEXT_ALONE_BOX = Box(168, 240, 1104, 1320)

# Foto con textos (Pb2 de M1b): se prueba de la más alta a la más baja, para
# dejar la foto lo más grande que se pueda.
PHOTO_HEIGHTS = (920, 760, 600)
_INNER = 48  # entre la foto y el texto, y al pie del marco


def photo_with_text_boxes(photo_height: int) -> tuple[Box, Box]:
    """El recuadro de la foto y el del texto de abajo, dentro del marco."""
    photo = Box(168, 168, 1104, photo_height)
    text_top = photo.top + photo_height + _INNER
    frame_bottom = FRAME_BOX.top + FRAME_BOX.height
    return photo, Box(168, text_top, 1104, frame_bottom - _INNER - text_top)


def collage_cells(count: int) -> list[Box]:
    """Las celdas del collage en orden de lectura, una por foto."""
    rows = _ROWS[count]
    row_height = _share(PAGE_HEIGHT - 2 * BORDER, len(rows))
    cells: list[Box] = []
    for row, columns in enumerate(rows):
        width = _share(PAGE_WIDTH - 2 * BORDER, columns)
        top = BORDER + row * (row_height + GAP)
        cells.extend(
            Box(BORDER + column * (width + GAP), top, width, row_height)
            for column in range(columns)
        )
    return cells


def _share(length: int, parts: int) -> int:
    return (length - GAP * (parts - 1)) // parts
