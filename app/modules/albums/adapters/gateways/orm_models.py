"""Modelos ORM de album, album_member, album_invitation, tag, album_tag,
photo y description (migración 0001).

Solo mapean las columnas que usan A1 a A4a; la ubicación de la foto (A4b) y
el último aviso anual (RF-14) se agregan cuando haga falta. Las tablas las
crea la migración.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Enum, FetchedValue
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.modules.albums.entities.album import AlbumRole, BaseCategory
from app.shared.adapters.orm_base import Base


class MemberRole(StrEnum):
    """Enum member_role de la base: el dueño no está en album_member (RN-03)."""

    EDITOR = AlbumRole.EDITOR.value
    VIEWER = AlbumRole.VIEWER.value


def _pg_enum(enum: type[StrEnum], name: str) -> Enum:
    # El tipo ya lo crea la migración; aquí solo se usa.
    return Enum(
        enum,
        name=name,
        create_type=False,
        values_callable=lambda members: [member.value for member in members],
    )


class AlbumRecord(Base):
    __tablename__ = "album"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    owner_id: Mapped[uuid.UUID]
    name: Mapped[str]
    base_category: Mapped[BaseCategory | None] = mapped_column(
        _pg_enum(BaseCategory, "base_category")
    )
    custom_category: Mapped[str | None]
    description: Mapped[str | None]
    date_start: Mapped[date | None]
    date_end: Mapped[date | None]
    created_at: Mapped[datetime]
    # Lo cambia el trigger trg_album_updated_at.
    updated_at: Mapped[datetime] = mapped_column(server_onupdate=FetchedValue())
    # Una foto del álbum o una imagen subida, nunca las dos (ck_album_one_cover).
    cover_photo_id: Mapped[uuid.UUID | None]
    cover_upload_key: Mapped[str | None]
    order_version: Mapped[int]  # D104
    text_order_version: Mapped[int]  # RN-94, D109


class PhotoRecord(Base):
    __tablename__ = "photo"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    album_id: Mapped[uuid.UUID]
    uploaded_by: Mapped[uuid.UUID | None]
    file_key: Mapped[str]
    thumbnail_key: Mapped[str]
    mime_type: Mapped[str]
    size_bytes: Mapped[int]
    width_px: Mapped[int]
    height_px: Mapped[int]
    taken_on: Mapped[date]
    taken_on_precision: Mapped[str]
    # El lugar (RN-84): los tres o ninguno; lo revisa PhotoLocation.
    location_name: Mapped[str | None]
    latitude: Mapped[Decimal | None]
    longitude: Mapped[Decimal | None]
    position: Mapped[int]  # RN-88: su lugar en el álbum
    created_at: Mapped[datetime]
    # Lo pone la base: DEFAULT now() al crear y el trigger trg_photo_updated_at
    # al cambiar (D64). La entidad no lo usa.
    updated_at: Mapped[datetime] = mapped_column(
        server_default=FetchedValue(), server_onupdate=FetchedValue()
    )


class DescriptionRecord(Base):
    __tablename__ = "description"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    album_id: Mapped[uuid.UUID]
    photo_id: Mapped[uuid.UUID | None]  # None: suelta (D34)
    written_by: Mapped[uuid.UUID | None]  # None: cuenta eliminada (RN-15)
    text: Mapped[str]
    # Su lugar entre los textos sueltos (RN-94); None en el de una foto.
    position: Mapped[int | None]
    created_at: Mapped[datetime]
    # Lo cambia el trigger trg_description_updated_at.
    updated_at: Mapped[datetime] = mapped_column(server_onupdate=FetchedValue())


class AlbumMemberRecord(Base):
    __tablename__ = "album_member"

    album_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    role: Mapped[MemberRole] = mapped_column(_pg_enum(MemberRole, "member_role"))


class TagRecord(Base):
    __tablename__ = "tag"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    # Siempre en minúsculas (ck_tag_name_lowercase, RN-73).
    name: Mapped[str]


class AlbumTagRecord(Base):
    __tablename__ = "album_tag"

    album_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    tag_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    added_by: Mapped[uuid.UUID | None]


class AlbumInvitationRecord(Base):
    __tablename__ = "album_invitation"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    album_id: Mapped[uuid.UUID]
    # Siempre en minúsculas: lo normaliza la entidad (RN-76).
    invited_email: Mapped[str]
    role: Mapped[MemberRole] = mapped_column(_pg_enum(MemberRole, "member_role"))
    token_hash: Mapped[str]
    invited_by: Mapped[uuid.UUID | None]
    created_at: Mapped[datetime]
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None]
    used_by: Mapped[uuid.UUID | None]
    revoked_at: Mapped[datetime | None]


class AlbumsPeopleBase(DeclarativeBase):
    """Base propia para leer app_user, como hace users: con la Base de shared,
    SQLAlchemy rechazaría una segunda clase para la tabla que mapea auth."""


class PersonRecord(AlbumsPeopleBase):
    """Solo lectura: albums nunca escribe en app_user (CLAUDE.md §7)."""

    __tablename__ = "app_user"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    username: Mapped[str]
    email: Mapped[str]
    first_name: Mapped[str]
    paternal_surname: Mapped[str]
