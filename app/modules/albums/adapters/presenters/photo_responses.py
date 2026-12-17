"""Esquemas de salida de las fotos (A4a, A4b). Nunca la clave del archivo."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class PhotoUploaderResponse(BaseModel):
    """Quién la subió, sin su correo (RN-78)."""

    first_name: str
    paternal_surname: str
    username: str


class LocationResponse(BaseModel):
    """El lugar de la foto (RN-35, RN-84): la app dibuja el mapa con esto."""

    name: str = Field(examples=["Machu Picchu, Cusco"])
    latitude: float = Field(examples=[-13.163141])
    longitude: float = Field(examples=[-72.545872])


class PhotoResponse(BaseModel):
    id: uuid.UUID
    taken_on: date = Field(
        description=(
            "Fecha de la foto. Con date_precision year es el 1 de enero; con "
            "month, el día 1 (RN-62, RN-85)."
        )
    )
    date_precision: Literal["year", "month", "day"] = Field(
        description="Qué se conoce de la fecha: el año, mes y año, o el día (RN-85)."
    )
    width_px: int
    height_px: int
    uploaded_by: PhotoUploaderResponse | None = Field(
        description="null si la cuenta ya no existe (RN-15)."
    )
    created_at: datetime
    location: LocationResponse | None = Field(
        description="null si la foto no tiene lugar (HU-23)."
    )


class PhotoPageResponse(BaseModel):
    items: list[PhotoResponse]
    next_cursor: str | None = Field(
        description=(
            "Texto opaco para pedir la página siguiente (se manda tal cual en "
            "cursor); null en la última."
        )
    )
