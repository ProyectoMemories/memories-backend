"""Limpieza de páginas sin fila (design §4)."""

import uuid
from datetime import timedelta

import pytest

from app.modules.memories.entities.memory import (
    Memory,
    MemoryOutput,
    MemoryStatus,
    page_file_key,
    thumbnail_key,
)
from app.modules.memories.use_cases.clean_up_pages import CleanUpPages
from app.modules.memories.use_cases.page_ports import (
    PageStorageError,
)
from tests.modules.memories.use_cases.fakes import (
    NOW,
    FakeMemoryGateway,
    FakePageStorage,
)

TWO_HOURS_AGO = NOW - timedelta(hours=2)


def _ready_memory(gateway: FakeMemoryGateway) -> str:
    memory = Memory(
        id=uuid.uuid4(),
        album_id=uuid.uuid4(),
        creator_id=uuid.uuid4(),
        title="Playa",
        output_type=MemoryOutput.COLLAGE,
        status=MemoryStatus.GENERATING,
        generated_at=TWO_HOURS_AGO,
        photo_count=1,
        text_count=0,
    )
    gateway.add(memory, [])
    key = page_file_key(memory.id, uuid.uuid4())
    gateway.mark_ready(memory.id, [key], NOW, TWO_HOURS_AGO)
    return key


def test_borra_solo_lo_viejo_que_no_es_de_una_pagina() -> None:
    gateway, storage = FakeMemoryGateway(), FakePageStorage()
    kept = _ready_memory(gateway)
    orphan = page_file_key(uuid.uuid4(), uuid.uuid4())
    recent = page_file_key(uuid.uuid4(), uuid.uuid4())
    for key in (kept, thumbnail_key(kept), orphan, thumbnail_key(orphan)):
        storage.files[key] = (b"x", TWO_HOURS_AGO)
    storage.files[recent] = (b"x", NOW - timedelta(minutes=5))
    storage.files["albums/a/photos/vieja"] = (b"x", TWO_HOURS_AGO)

    deleted = CleanUpPages(gateway, storage, lambda: NOW).execute()

    assert deleted == 2
    assert set(storage.files) == {
        kept,
        thumbnail_key(kept),
        recent,  # quizá el recuerdo todavía se está generando
        "albums/a/photos/vieja",  # fuera de memories/: es de las fotos
    }


def test_un_s3_caido_es_page_storage_error() -> None:
    storage = FakePageStorage()
    storage.failing = True
    with pytest.raises(PageStorageError):
        CleanUpPages(FakeMemoryGateway(), storage, lambda: NOW).execute()
