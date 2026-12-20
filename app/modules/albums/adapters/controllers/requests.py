"""Esquemas de entrada de albums: validan el formato antes del interactor.

Las reglas (largos, una categoría, fechas) las vuelve a revisar la entidad;
aquí se rechaza lo que ni siquiera tiene buen formato, con 422.
"""

import uuid
from datetime import date
from typing import Annotated, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

from app.modules.albums.entities.album import (
    CUSTOM_CATEGORY_MAX,
    DESCRIPTION_MAX,
    NAME_MAX,
    AlbumDates,
    BaseCategory,
    Category,
    PhotoOrder,
)
from app.modules.albums.entities.errors import InvalidTagError
from app.modules.albums.entities.tag import TagName
from app.modules.albums.use_cases.create_album import NewAlbum
from app.modules.albums.use_cases.update_album import UNCHANGED, AlbumChanges

AlbumName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_MAX)
]
CustomCategory = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=CUSTOM_CATEGORY_MAX
    ),
]
Description = Annotated[str, Field(max_length=DESCRIPTION_MAX)]


def _one_category(base: BaseCategory | None, custom: str | None) -> Category:
    if (base is None) == (custom is None):
        raise PydanticCustomError(
            "one_category",
            "Elige una categoría base o escribe una propia, no las dos.",
        )
    return (
        Category.of_base(base) if base is not None else Category.of_custom(custom or "")
    )


def _check_dates(start: date | None, end: date | None) -> None:
    if end is not None and start is None:
        raise PydanticCustomError(
            "album_dates", "Una fecha de fin necesita fecha de inicio."
        )
    if start is not None and end is not None and end < start:
        raise PydanticCustomError(
            "album_dates", "La fecha de fin no puede ser anterior a la de inicio."
        )


class CreateAlbumRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: AlbumName
    base_category: BaseCategory | None = None
    custom_category: CustomCategory | None = None
    description: Description | None = None
    date_start: date | None = None
    date_end: date | None = None

    @model_validator(mode="after")
    def _rules(self) -> Self:
        _one_category(self.base_category, self.custom_category)
        _check_dates(self.date_start, self.date_end)
        return self

    def to_new_album(self) -> NewAlbum:
        return NewAlbum(
            name=self.name,
            category=_one_category(self.base_category, self.custom_category),
            description=self.description,
            dates=AlbumDates.of(self.date_start, self.date_end),
        )


class UpdateAlbumRequest(BaseModel):
    """Lo que no llega no cambia (HU-04).

    La categoría que llega reemplaza a la anterior, sea base o propia: basta
    mandar una (la otra puede llegar en null). Las dos con valor, o solo null,
    dan 422. La fecha completa se revisa en la entidad, junto con la guardada.
    """

    model_config = ConfigDict(extra="forbid")

    name: AlbumName | None = None
    base_category: BaseCategory | None = None
    custom_category: CustomCategory | None = None
    description: Description | None = None
    date_start: date | None = None
    date_end: date | None = None
    photo_order: PhotoOrder | None = Field(
        default=None, description="En qué orden se ven las fotos (RN-87)"
    )

    @model_validator(mode="after")
    def _rules(self) -> Self:
        sent = self.model_fields_set
        if "name" in sent and self.name is None:
            raise PydanticCustomError(
                "name_required", "El nombre no puede quedar vacío."
            )
        if "photo_order" in sent and self.photo_order is None:
            raise PydanticCustomError(
                "photo_order_required", "Elige uno de los órdenes del álbum."
            )
        if sent & {"base_category", "custom_category"}:
            _one_category(self.base_category, self.custom_category)
        # Las fechas no se revisan aquí: la entidad las junta con las guardadas
        # y responde siempre invalid_album_dates (un solo código por regla).
        return self

    def to_changes(self) -> AlbumChanges:
        sent = self.model_fields_set
        return AlbumChanges(
            name=self.name if "name" in sent and self.name is not None else UNCHANGED,
            category=(
                _one_category(self.base_category, self.custom_category)
                if sent & {"base_category", "custom_category"}
                else UNCHANGED
            ),
            description=self.description if "description" in sent else UNCHANGED,
            date_start=self.date_start if "date_start" in sent else UNCHANGED,
            date_end=self.date_end if "date_end" in sent else UNCHANGED,
            photo_order=self.photo_order or UNCHANGED,
        )


class AddTagRequest(BaseModel):
    """Una etiqueta como la escribe la persona: con o sin '#' (HU-06)."""

    model_config = ConfigDict(extra="forbid")

    # Tope holgado (la regla es 50): corta textos enormes antes de normalizarlos.
    name: str = Field(max_length=200, examples=["#Cusco"])

    @field_validator("name")
    @classmethod
    def _format(cls, value: str) -> str:
        try:
            TagName.parse(value)
        except InvalidTagError as error:
            raise PydanticCustomError("tag_format", error.message) from error
        return value

    def to_tag_name(self) -> TagName:
        return TagName.parse(self.name)


class SetCoverRequest(BaseModel):
    """Una foto del mismo álbum como portada (RN-23)."""

    model_config = ConfigDict(extra="forbid")

    photo_id: uuid.UUID
