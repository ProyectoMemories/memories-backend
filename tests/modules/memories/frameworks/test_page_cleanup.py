"""Limpieza de páginas contra PostgreSQL (design §4)."""

import asyncio
import logging
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.modules.memories.entities.memory import page_file_key
from app.modules.memories.frameworks import page_cleanup
from app.modules.memories.frameworks.page_cleanup import (
    clean_up_pages_once,
    clean_up_pages_periodically,
)
from app.shared.frameworks.database import create_sessionmaker
from tests.modules.memories.use_cases.fakes import FakePageStorage


@pytest.fixture
def sessions(migrated_db: str, database_url: str) -> Iterator[sessionmaker[Session]]:
    made = create_sessionmaker(database_url)
    yield made
    made.kw["bind"].dispose()


def test_borra_las_paginas_viejas_sin_fila(sessions: sessionmaker[Session]) -> None:
    storage = FakePageStorage()
    orphan = page_file_key(uuid.uuid4(), uuid.uuid4())
    storage.files[orphan] = (b"x", datetime.now(UTC) - timedelta(hours=2))

    assert clean_up_pages_once(sessions, storage) == 1
    assert storage.files == {}


def test_la_tarea_periodica_registra_el_fallo_y_sigue(
    sessions: sessionmaker[Session], caplog: pytest.LogCaptureFixture
) -> None:
    storage = FakePageStorage()
    storage.failing = True

    async def one_round() -> None:
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(clean_up_pages_periodically(sessions, storage, 1), 1)

    with caplog.at_level(logging.ERROR, logger=page_cleanup.__name__):
        asyncio.run(one_round())

    assert "La limpieza de páginas de recuerdos falló" in caplog.text
