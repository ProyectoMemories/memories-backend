"""ListMemories, GetMemory y GetMemoryPage (HU-03 a HU-05, RN-33, D60)."""

import dataclasses
import uuid
from datetime import timedelta

import pytest

from app.modules.memories.entities.errors import MemoryNotFoundError
from app.modules.memories.entities.memory import (
    MEMORIES_PAGE_SIZE,
    ItemChoice,
    MemoryStatus,
)
from tests.modules.memories.use_cases.kit import MemoriesKit


@pytest.fixture
def kit() -> MemoriesKit:
    return MemoriesKit()


def test_todos_los_miembros_ven_la_lista_con_lo_que_pueden_borrar(
    kit: MemoriesKit,
) -> None:
    kit.ready(user=kit.editor)

    for user, can_delete in (
        (kit.owner, True),
        (kit.editor, True),
        (kit.viewer, False),
    ):
        page = kit.list_memories().execute(user, kit.album_id, None)
        assert [shown.can_delete for shown in page.items] == [can_delete]


def test_la_lista_va_del_mas_reciente_de_a_30(kit: MemoriesKit) -> None:
    kit.limits = dataclasses.replace(kit.limits, max_memories_per_user=100)
    ids = []
    for _ in range(MEMORIES_PAGE_SIZE + 2):
        kit.now += timedelta(seconds=1)
        ids.append(kit.ready())

    first = kit.list_memories().execute(kit.owner, kit.album_id, None)
    rest = kit.list_memories().execute(kit.owner, kit.album_id, first.next_cursor)

    assert len(first.items) == MEMORIES_PAGE_SIZE
    assert rest.next_cursor is None
    shown = [s.view.memory.id for s in first.items + rest.items]
    assert shown == list(reversed(ids))


def test_uno_que_se_quedo_generandose_se_muestra_fallido(kit: MemoriesKit) -> None:
    memory = kit.generate([ItemChoice(photo_id=kit.photo().id)]).view.memory
    kit.now += timedelta(minutes=11)

    shown = kit.get_memory().execute(kit.viewer, kit.album_id, memory.id)

    assert shown.status is MemoryStatus.FAILED


def test_alguien_de_afuera_no_ve_nada(kit: MemoriesKit) -> None:
    memory_id = kit.ready()
    outsider = uuid.uuid4()
    with pytest.raises(MemoryNotFoundError):
        kit.list_memories().execute(outsider, kit.album_id, None)
    with pytest.raises(MemoryNotFoundError):
        kit.get_memory().execute(outsider, kit.album_id, memory_id)
    with pytest.raises(MemoryNotFoundError):
        kit.get_page().execute(outsider, kit.album_id, memory_id, 1, thumbnail=False)


def test_un_recuerdo_de_otro_album_es_404(kit: MemoriesKit) -> None:
    memory_id = kit.ready()
    other_album = uuid.uuid4()
    kit.content.roles[(other_album, kit.owner)] = kit.content.roles[
        (kit.album_id, kit.owner)
    ]
    with pytest.raises(MemoryNotFoundError):
        kit.get_memory().execute(kit.owner, other_album, memory_id)
    with pytest.raises(MemoryNotFoundError):
        kit.get_page().execute(kit.owner, other_album, memory_id, 1, thumbnail=False)


def test_un_lector_baja_la_pagina_y_su_miniatura(kit: MemoriesKit) -> None:
    memory_id = kit.ready()

    page = kit.get_page().execute(
        kit.viewer, kit.album_id, memory_id, 1, thumbnail=False
    )
    mini = kit.get_page().execute(
        kit.viewer, kit.album_id, memory_id, 1, thumbnail=True
    )

    assert (page.data, mini.data) == (b"collage", b"collage-mini")
    assert page.content_type == "image/jpeg"


@pytest.mark.parametrize("position", [0, 2])
def test_una_pagina_que_no_existe_es_404(kit: MemoriesKit, position: int) -> None:
    memory_id = kit.ready()
    with pytest.raises(MemoryNotFoundError):
        kit.get_page().execute(
            kit.owner, kit.album_id, memory_id, position, thumbnail=False
        )


def test_un_recuerdo_que_no_esta_listo_no_tiene_paginas(kit: MemoriesKit) -> None:
    memory = kit.generate([ItemChoice(photo_id=kit.photo().id)]).view.memory
    with pytest.raises(MemoryNotFoundError):
        kit.get_page().execute(kit.owner, kit.album_id, memory.id, 1, thumbnail=False)
