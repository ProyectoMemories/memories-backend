"""Reparto del texto en líneas (RN-95), con un ancho fijo por letra."""

from app.modules.memories.adapters.services.text_pages import (
    LARGEST_SIZE,
    SMALLEST_SIZE,
    fit,
    lines_that_fit,
    wrap,
)


def _measure(text: str, size: int) -> float:
    return len(text) * size / 2  # cada letra mide medio tamaño


def test_un_texto_corto_va_con_la_letra_mas_grande() -> None:
    block = fit("Hola", 1000, 500, _measure)
    assert block.size == LARGEST_SIZE
    assert block.lines == ["Hola"]


def test_un_texto_largo_baja_la_letra_hasta_que_cabe() -> None:
    text = "palabra " * 60
    block = fit(text, 1000, 500, _measure)
    assert SMALLEST_SIZE <= block.size < LARGEST_SIZE
    assert len(block.lines) <= lines_that_fit(block, 500)


def test_si_no_cabe_con_la_minima_lleva_todas_las_lineas() -> None:
    text = "palabra " * 400
    block = fit(text, 1000, 500, _measure)
    assert block.size == SMALLEST_SIZE
    assert len(block.lines) > lines_that_fit(block, 500)
    assert " ".join(block.lines).split() == text.split()


def test_respeta_los_saltos_de_linea() -> None:
    assert wrap("uno\ndos", 40, 1000, _measure) == ["uno", "dos"]


def test_una_palabra_muy_larga_se_corta_por_letras() -> None:
    lines = wrap("a" * 30, 40, 200, _measure)  # caben 10 letras por línea
    assert lines == ["a" * 10] * 3
