"""Esquemas de salida de albums."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.modules.albums.entities.album import AlbumRole, BaseCategory


class AlbumResponse(BaseModel):
    id: uuid.UUID
    name: str
    base_category: BaseCategory | None = Field(
        description="Una de las 8 base; null si la categoría es propia (RN-63)."
    )
    custom_category: str | None = Field(
        description="Categoría propia de este álbum; null si es una base."
    )
    description: str | None
    date_start: date | None = Field(description="Fecha única o inicio del rango.")
    date_end: date | None = Field(description="Fin del rango; null si es fecha única.")
    role: AlbumRole = Field(description="Tu rol en el álbum (RN-03).")
    created_at: datetime
    updated_at: datetime


class AlbumPageResponse(BaseModel):
    items: list[AlbumResponse]
    next_cursor: uuid.UUID | None = Field(
        description="Para pedir la página siguiente; null en la última."
    )
