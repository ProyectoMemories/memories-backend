"""RenderMemory: el armado después de responder (P1, RN-93)."""

import dataclasses
from collections.abc import Sequence
from datetime import timedelta

import pytest

from app.modules.memories.entities.memory import (
    ItemChoice,
    MemoryStatus,
    thumbnail_key,
)
from app.modules.memories.use_cases.page_ports import (
    BookEntry,
    PagePhoto,
    RenderedPage,
)
from tests.modules.memories.use_cases.kit import MemoriesKit


@pytest.fixture
def kit() -> MemoriesKit:
    return MemoriesKit()


def test_un_libro_queda_listo_con_una_pagina_por_foto(kit: MemoriesKit) -> None:
    beach = kit.photo("En la playa")
    hill = kit.photo()
    first = kit.text("Un día para no olvidar")
    last = kit.text("Y volvimos de noche")
    memory = kit.generate(
        [
            ItemChoice(photo_id=beach.id, with_description=True),
            ItemChoice(description_id=first.id),
            ItemChoice(photo_id=hill.id),
            ItemChoice(description_id=last.id),
        ]
    ).view.memory

    kit.render(memory.id)

    ready = kit.memories.memories[memory.id]
    assert (ready.status, ready.page_count) == (MemoryStatus.READY, 2)
    [entries] = kit.renderer.books
    assert entries == [
        BookEntry(
            PagePhoto(kit.content.files[beach.file_key]),
            ("En la playa", "Un día para no olvidar"),
        ),
        BookEntry(
            PagePhoto(kit.content.files[hill.file_key]), ("Y volvimos de noche",)
        ),
    ]
    keys = kit.memories.page_keys_of(memory.id)
    assert all(k.startswith(f"memories/{memory.id}/") for k in keys)
    assert set(kit.storage.files) == {*keys, *map(thumbnail_key, keys)}


def test_un_collage_es_una_sola_pagina(kit: MemoriesKit) -> None:
    photos = [kit.photo() for _ in range(3)]
    memory = kit.generate([ItemChoice(photo_id=p.id) for p in photos]).view.memory

    kit.render(memory.id)

    assert kit.memories.memories[memory.id].page_count == 1
    assert len(kit.renderer.collages[0]) == 3


def test_si_falta_una_foto_queda_fallido_y_borra_lo_subido(kit: MemoriesKit) -> None:
    kept, gone = kit.photo(), kit.photo()
    memory = kit.generate(
        [ItemChoice(photo_id=kept.id), ItemChoice(photo_id=gone.id)]
    ).view.memory
    del kit.content.photos[gone.id]  # la borraron antes del armado (RN-58)

    kit.render(memory.id)

    assert kit.memories.memories[memory.id].status is MemoryStatus.FAILED
    assert kit.storage.files == {}


def test_si_cambio_el_texto_de_la_foto_queda_fallido(kit: MemoriesKit) -> None:
    photo = kit.photo("En la playa")
    memory = kit.generate(
        [ItemChoice(photo_id=photo.id, with_description=True)]
    ).view.memory
    other_text = dataclasses.replace(photo, description_id=None, description_text=None)
    kit.content.photos[photo.id] = (kit.album_id, other_text)

    kit.render(memory.id)

    assert kit.memories.memories[memory.id].status is MemoryStatus.FAILED


def test_si_s3_falla_queda_fallido(kit: MemoriesKit) -> None:
    memory = kit.generate([ItemChoice(photo_id=kit.photo().id)]).view.memory
    kit.storage.failing = True

    kit.render(memory.id)

    assert kit.memories.memories[memory.id].status is MemoryStatus.FAILED


def test_pasado_el_plazo_queda_fallido_y_no_deja_paginas(kit: MemoriesKit) -> None:
    memory = kit.generate([ItemChoice(photo_id=kit.photo().id)]).view.memory
    kit.now += timedelta(minutes=11)

    kit.render(memory.id)

    assert kit.memories.memories[memory.id].status is MemoryStatus.FAILED
    assert kit.storage.files == {}


def test_si_lo_borraron_no_hace_nada(kit: MemoriesKit) -> None:
    memory = kit.generate([ItemChoice(photo_id=kit.photo().id)]).view.memory
    kit.memories.delete(kit.album_id, memory.id)

    kit.render(memory.id)

    assert kit.renderer.collages == []
    assert kit.storage.files == {}


def test_si_lo_borran_mientras_se_arma_borra_lo_subido(kit: MemoriesKit) -> None:
    memory = kit.generate([ItemChoice(photo_id=kit.photo().id)]).view.memory
    real_collage = kit.renderer.collage

    def collage_and_delete(photos: Sequence[PagePhoto]) -> RenderedPage:
        kit.memories.delete(kit.album_id, memory.id)
        return real_collage(photos)

    kit.renderer.collage = collage_and_delete  # type: ignore[method-assign]

    kit.render(memory.id)

    assert kit.storage.files == {}


def test_un_error_inesperado_lo_deja_fallido_al_momento(kit: MemoriesKit) -> None:
    memory = kit.generate([ItemChoice(photo_id=kit.photo().id)]).view.memory

    def broken(photos: Sequence[PagePhoto]) -> RenderedPage:
        raise RuntimeError("un bug")

    kit.renderer.collage = broken  # type: ignore[method-assign]

    kit.render(memory.id)

    assert kit.memories.memories[memory.id].status is MemoryStatus.FAILED


def test_suelta_la_base_antes_de_bajar_las_fotos(kit: MemoriesKit) -> None:
    memory = kit.generate([ItemChoice(photo_id=kit.photo().id)]).view.memory
    commits_at_download: list[int] = []
    real_photo_file = kit.content.photo_file

    def photo_file(file_key: str) -> bytes:
        commits_at_download.append(kit.unit_of_work.commits)
        return real_photo_file(file_key)

    kit.content.photo_file = photo_file  # type: ignore[method-assign]

    kit.render(memory.id)

    assert commits_at_download == [2]  # el de generar y el que cierra la lectura
