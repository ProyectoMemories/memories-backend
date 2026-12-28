"""Esquemas de salida de albums."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.albums.entities.album import AlbumRole, BaseCategory


class AlbumSummaryResponse(BaseModel):
    """Un álbum en la lista de Inicio: sin etiquetas (spec albums §7.2)."""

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
    cover: Literal["photo", "upload"] | None = Field(
        description=(
            "Portada: una foto del álbum, una imagen subida o null (RN-23, "
            "RN-24). Los bytes salen de GET /albums/{id}/cover."
        )
    )
    cover_photo_id: uuid.UUID | None = Field(
        description="La foto de portada, cuando cover es 'photo'."
    )
    created_at: datetime
    updated_at: datetime


class TagResponse(BaseModel):
    name: str = Field(description="En minúsculas y sin '#' (RN-73).")
    removable: bool = Field(description="Si tú puedes quitarla (RN-72).")


class AlbumResponse(AlbumSummaryResponse):
    """Un álbum abierto: con sus etiquetas en orden alfabético (A2)."""

    tags: list[TagResponse]
    standalone_description_count: int = Field(
        description='Cuántos textos sueltos tiene (A5, P4): "3 TEXTOS SUELTOS".'
    )
    memory_count: int = Field(
        description="Cuántos recuerdos tiene, sin contar los fallidos (M1, P6)."
    )


class AlbumTagsResponse(BaseModel):
    tags: list[TagResponse]


class AlbumOwnerResponse(BaseModel):
    """El dueño del álbum, sin su correo (RN-78)."""

    first_name: str
    paternal_surname: str
    username: str


class AlbumListItemResponse(AlbumSummaryResponse):
    """Un álbum de la lista: con su dueño, para "COMPARTIDOS CONMIGO" (A3b)."""

    owner: AlbumOwnerResponse = Field(
        description="En los tuyos eres tú; la app lo muestra en los compartidos."
    )


class AlbumPageResponse(BaseModel):
    items: list[AlbumListItemResponse]
    next_cursor: uuid.UUID | None = Field(
        description="Para pedir la página siguiente; null en la última."
    )
