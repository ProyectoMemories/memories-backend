"""Modelos ORM de memory, memory_item y memory_page (migración 0001).

Las tablas las crea la migración. app_user se lee con un modelo propio de
solo lectura, como en albums y users: con la Base de shared, SQLAlchemy
rechazaría una segunda clase para la tabla que mapea auth.
"""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import Enum
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.modules.memories.entities.memory import ItemKind, MemoryOutput, MemoryStatus
from app.shared.adapters.orm_base import Base


def _pg_enum(enum: type[StrEnum], name: str) -> Enum:
    # El tipo ya lo crea la migración; aquí solo se usa.
    return Enum(
        enum,
        name=name,
        create_type=False,
        values_callable=lambda members: [member.value for member in members],
    )


class MemoryRecord(Base):
    __tablename__ = "memory"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    album_id: Mapped[uuid.UUID]
    creator_id: Mapped[uuid.UUID | None]  # None: cuenta eliminada (RN-15)
    title: Mapped[str]
    output_type: Mapped[MemoryOutput] = mapped_column(
        _pg_enum(MemoryOutput, "memory_output")
    )
    status: Mapped[MemoryStatus] = mapped_column(
        _pg_enum(MemoryStatus, "memory_status")
    )
    generated_at: Mapped[datetime]


class MemoryItemRecord(Base):
    __tablename__ = "memory_item"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    memory_id: Mapped[uuid.UUID]
    album_id: Mapped[uuid.UUID]  # copia de memory.album_id: mismo álbum (RN-56)
    position: Mapped[int]
    item_kind: Mapped[ItemKind] = mapped_column(_pg_enum(ItemKind, "memory_item_kind"))
    # Quedan en None si después se borra la foto o el texto (RN-58).
    photo_id: Mapped[uuid.UUID | None]
    description_id: Mapped[uuid.UUID | None]


class MemoryPageRecord(Base):
    __tablename__ = "memory_page"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    memory_id: Mapped[uuid.UUID]
    position: Mapped[int]
    file_key: Mapped[str]
    created_at: Mapped[datetime]


class MemoriesPeopleBase(DeclarativeBase):
    """Base propia para leer app_user."""


class CreatorRecord(MemoriesPeopleBase):
    """Solo lectura: memories nunca escribe en app_user (CLAUDE.md §7)."""

    __tablename__ = "app_user"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    username: Mapped[str]
    first_name: Mapped[str]
    paternal_surname: Mapped[str]
