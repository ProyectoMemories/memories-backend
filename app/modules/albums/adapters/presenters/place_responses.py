"""Esquemas de salida del buscador de lugares (A4b, HU-24)."""

from pydantic import BaseModel, Field

from app.modules.albums.entities.place import Place


class PlaceResponse(BaseModel):
    """Un lugar para elegir. La app guarda en la foto un nombre corto armado
    con `name` y `detail` (P5), no la dirección completa."""

    name: str = Field(examples=["Machu Picchu"])
    detail: str = Field(
        examples=["Aguas Calientes, Cusco, Perú"],
        description="Localidad, región y país; puede venir vacío.",
    )
    latitude: float = Field(examples=[-13.163141])
    longitude: float = Field(examples=[-72.545872])


class PlaceListResponse(BaseModel):
    items: list[PlaceResponse] = Field(description="Hasta 5; vacía si no hay.")


def present_place(place: Place) -> PlaceResponse:
    return PlaceResponse(
        name=place.name,
        detail=place.detail,
        latitude=float(place.latitude),
        longitude=float(place.longitude),
    )


def present_places(places: list[Place]) -> PlaceListResponse:
    return PlaceListResponse(items=[present_place(place) for place in places])
