"""Esquemas de salida de las fotos (A4a). Nunca la clave del archivo."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field


class PhotoUploaderResponse(BaseModel):
    """Quién la subió, sin su correo (RN-78)."""

    first_name: str
    paternal_surname: str
    username: str


class PhotoResponse(BaseModel):
    id: uuid.UUID
    taken_on: date = Field(
        description="Fecha de la foto; si day_known es false, el día es 1 (RN-62)."
    )
    day_known: bool = Field(description="Si se conoce el día (RN-81).")
    width_px: int
    height_px: int
    uploaded_by: PhotoUploaderResponse | None = Field(
        description="null si la cuenta ya no existe (RN-15)."
    )
    created_at: datetime


class PhotoPageResponse(BaseModel):
    items: list[PhotoResponse]
    next_cursor: str | None = Field(
        description=(
            "Texto opaco para pedir la página siguiente (se manda tal cual en "
            "cursor); null en la última."
        )
    )
