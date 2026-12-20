"""Entradas de las fotos: los campos del formulario al subir (A4a, HU-22), el
cambio de fecha y lugar (A4b, HU-25, P4) y el orden a mano (A4e, HU-31).

La fecha y el lugar los revisan las entidades (invalid_photo_date,
invalid_location): aquí solo se arman los datos.
"""

import uuid

from fastapi import UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app.modules.albums.adapters.controllers.file_responses import read_upload
from app.modules.albums.use_cases.album_photos import (
    DateParts,
    LocationParts,
    NewPhoto,
    PhotoChanges,
)

_DATE_FIELDS = {"year", "month", "day"}
MAX_ARRANGED_PHOTOS = 5000  # P4 de A4e: tope del cuerpo, no del álbum


class PhotoForm(BaseModel):
    """El multipart de subir: el archivo, la fecha y, si se quiere, el lugar."""

    file: UploadFile = Field(description="JPEG, PNG o WebP de hasta 5 MB")
    year: int = Field(description="Obligatorio, de 1900 al actual (RN-85)")
    month: int | None = Field(
        default=None, description="1 a 12; sin mes, solo el año (RN-85)"
    )
    day: int | None = Field(default=None, description="Opcional; pide el mes")
    location_name: str | None = Field(
        default=None,
        description="Lugar (HU-22): los tres campos juntos o ninguno (RN-84)",
    )
    latitude: float | None = Field(default=None, description="-90 a 90")
    longitude: float | None = Field(default=None, description="-180 a 180")

    def to_new_photo(self) -> NewPhoto:
        data = read_upload(self.file)
        location = LocationParts(self.location_name, self.latitude, self.longitude)
        return NewPhoto(data, self.year, self.month, self.day, location)


class LocationRequest(BaseModel):
    """Los tres juntos (RN-84); a medias responde invalid_location."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, examples=["Machu Picchu, Cusco"])
    latitude: float | None = Field(default=None, examples=[-13.163141])
    longitude: float | None = Field(default=None, examples=[-72.545872])


class UpdatePhotoRequest(BaseModel):
    """La fecha va completa (P4 de A4d): si llega `year`, `month` o `day`, la
    fecha nueva son los tres y los que faltan cuentan como null (`month` null:
    solo el año; `day` null: mes y año, RN-85). Sin año: invalid_photo_date.
    `location` null quita el lugar."""

    model_config = ConfigDict(extra="forbid")

    year: int | None = None
    month: int | None = None
    day: int | None = None
    location: LocationRequest | None = None

    def to_changes(self) -> PhotoChanges:
        date_sent = bool(self.model_fields_set & _DATE_FIELDS)
        date = DateParts(self.year, self.month, self.day) if date_sent else None
        location_sent = "location" in self.model_fields_set
        location = (
            LocationParts(
                self.location.name, self.location.latitude, self.location.longitude
            )
            if self.location is not None
            else None
        )
        return PhotoChanges(date, location_sent, location)


class ArrangePhotosRequest(BaseModel):
    """Todas las fotos del álbum, una vez cada una, en el orden nuevo (RN-88)."""

    model_config = ConfigDict(extra="forbid")

    photo_ids: list[uuid.UUID] = Field(min_length=1, max_length=MAX_ARRANGED_PHOTOS)
