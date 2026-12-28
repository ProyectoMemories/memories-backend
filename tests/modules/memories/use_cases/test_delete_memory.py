"""DeleteMemory (HU-06, RN-33, D97)."""

import uuid

import pytest

from app.modules.memories.entities.errors import (
    MemoryNotFoundError,
    MemoryPermissionDeniedError,
)
from tests.modules.memories.use_cases.kit import MemoriesKit


@pytest.fixture
def kit() -> MemoriesKit:
    return MemoriesKit()


def test_el_dueno_borra_cualquiera_con_sus_paginas(kit: MemoriesKit) -> None:
    memory_id = kit.ready(user=kit.editor, photos=2)
    assert kit.storage.files

    kit.delete_memory().execute(kit.owner, kit.album_id, memory_id)

    assert memory_id not in kit.memories.memories
    assert kit.storage.files == {}  # páginas y miniaturas


def test_un_editor_borra_los_suyos_y_no_los_ajenos(kit: MemoriesKit) -> None:
    own, others = kit.ready(user=kit.editor), kit.ready(user=kit.owner)

    kit.delete_memory().execute(kit.editor, kit.album_id, own)
    with pytest.raises(MemoryPermissionDeniedError):
        kit.delete_memory().execute(kit.editor, kit.album_id, others)
    assert others in kit.memories.memories


def test_un_lector_no_borra(kit: MemoriesKit) -> None:
    memory_id = kit.ready()
    with pytest.raises(MemoryPermissionDeniedError):
        kit.delete_memory().execute(kit.viewer, kit.album_id, memory_id)


def test_alguien_de_afuera_recibe_404(kit: MemoriesKit) -> None:
    memory_id = kit.ready()
    with pytest.raises(MemoryNotFoundError):
        kit.delete_memory().execute(uuid.uuid4(), kit.album_id, memory_id)


def test_si_s3_falla_igual_se_borra_y_la_limpieza_recoge(kit: MemoriesKit) -> None:
    memory_id = kit.ready()
    kit.storage.failing = True

    kit.delete_memory().execute(kit.owner, kit.album_id, memory_id)

    assert memory_id not in kit.memories.memories
    assert kit.unit_of_work.commits >= 1
