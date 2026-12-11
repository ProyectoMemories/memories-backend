"""Esquemas de salida de las invitaciones (A3, D96)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.albums.entities.album import AlbumRole


class InvitationResponse(BaseModel):
    """Una invitación pendiente; solo la ve el dueño (RN-78)."""

    id: uuid.UUID
    email: str
    role: AlbumRole = Field(description="editor o viewer.")
    created_at: datetime
    expires_at: datetime = Field(description="24 h después de crearla (RN-28).")


class InvitationListResponse(BaseModel):
    items: list[InvitationResponse] = Field(
        description="Pendientes, de la más nueva a la más antigua."
    )


class InviterResponse(BaseModel):
    """Quien invita, sin su correo (RN-78)."""

    first_name: str
    paternal_surname: str
    username: str


class InvitationPreviewResponse(BaseModel):
    album_id: uuid.UUID
    album_name: str
    role: AlbumRole
    invited_by: InviterResponse | None = Field(
        description="null si esa cuenta ya no existe."
    )
    expires_at: datetime


class JoinedAlbumResponse(BaseModel):
    album_id: uuid.UUID
    role: AlbumRole = Field(
        description="Tu rol en el álbum; si ya eras miembro, el que tenías."
    )
