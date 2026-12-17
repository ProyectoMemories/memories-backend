"""Entradas de las fotos: los campos del formulario al subir (A4a, HU-22) y
el cambio de fecha y lugar (A4b, HU-25, P4).

La fecha y el lugar los revisan las entidades (invalid_photo_date,
invalid_location): aquí solo se arman los datos.
"""

from typing import Self

from fastapi import UploadFile
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.albums.adapters.controllers.file_responses import read_upload
from app.modules.albums.entities.errors import InvalidPhotoDateError
from app.modules.albums.use_cases.album_photos import (
    DateParts,
    LocationParts,
    NewPhoto,
    PhotoChanges,
)

_DATE_FIELDS = {"year", "month", "day"}


class PhotoForm(BaseModel):
    """El multipart de subir: el archivo, la fecha y, si se quiere, el lugar."""

    file: UploadFile = Field(description="JPEG, PNG o WebP de hasta 5 MB")
    year: int
    month: int = Field(description="1 a 12")
    day: int | None = Field(default=None, description="Opcional (RN-55)")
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
    """`year`, `month` y `day` van juntos (`day` null: sin día, RN-81).
    `location` null quita el lugar."""

    model_config = ConfigDict(extra="forbid")

    year: int | None = None
    month: int | None = None
    day: int | None = None
    location: LocationRequest | None = None

    @model_validator(mode="after")
    def _date_together(self) -> Self:
        sent = self.model_fields_set & _DATE_FIELDS
        if sent and (sent != _DATE_FIELDS or self.year is None or self.month is None):
            # Un error de negocio y no de formato: mismo código que una fecha
            # inválida (un solo código por regla).
            raise InvalidPhotoDateError
        return self

    def to_changes(self) -> PhotoChanges:
        date = (
            DateParts(self.year, self.month, self.day)
            if self.year is not None and self.month is not None
            else None
        )
        location_sent = "location" in self.model_fields_set
        location = (
            LocationParts(
                self.location.name, self.location.latitude, self.location.longitude
            )
            if self.location is not None
            else None
        )
        return PhotoChanges(date, location_sent, location)
