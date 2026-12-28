"""Esquemas de salida de los recuerdos (M1, design §2)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.memories.entities.memory import MemoryOutput, MemoryStatus


class MemoryCreatorResponse(BaseModel):
    """Quién lo generó, sin su correo (RN-78)."""

    first_name: str
    paternal_surname: str
    username: str


class MemoryResponse(BaseModel):
    id: uuid.UUID
    title: str = Field(description="De 1 a 100 caracteres (RN-36).")
    output_type: MemoryOutput = Field(
        description="collage si son solo fotos; book si hay algún texto (RN-57)."
    )
    status: MemoryStatus = Field(
        description=(
            "generating mientras se arma; ready con sus páginas; failed si no se "
            "pudo armar (o si lleva más de 10 minutos generándose, P1)."
        )
    )
    generated_at: datetime
    created_by: MemoryCreatorResponse | None = Field(
        description="null si la cuenta ya no existe (RN-15)."
    )
    page_count: int = Field(description="0 mientras se genera o si falló.")
    photo_count: int = Field(description='Para la tarjeta: "3 fotos · 3 textos".')
    text_count: int
    can_delete: bool = Field(
        description=(
            "Si tú puedes borrarlo: el dueño, o el editor que lo generó (RN-33)."
        )
    )


class MemoryPageResponse(BaseModel):
    items: list[MemoryResponse]
    next_cursor: str | None = Field(
        description=(
            "Texto opaco para pedir la página siguiente (se manda tal cual en "
            "cursor); null en la última."
        )
    )
