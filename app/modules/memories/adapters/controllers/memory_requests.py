"""Entrada para generar un recuerdo (design §2).

Las reglas (título, elementos, tope de fotos) las revisa la entidad y
responden invalid_memory; los topes de aquí solo limitan el cuerpo.
"""

import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.modules.memories.entities.memory import ItemChoice

MAX_BODY_TITLE = 400  # deja pasar espacios de sobra; la entidad corta en 100
MAX_BODY_ITEMS = 100  # fotos (hasta 10) y textos sueltos


class MemoryItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    photo_id: uuid.UUID | None = Field(
        default=None, description="Una foto del álbum (o description_id)."
    )
    with_description: bool = Field(
        default=False, description="Si la foto va con su texto (RN-56)."
    )
    description_id: uuid.UUID | None = Field(
        default=None, description="Un texto suelto del álbum (o photo_id)."
    )

    def to_choice(self) -> ItemChoice:
        return ItemChoice(self.photo_id, self.description_id, self.with_description)


class GenerateMemoryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(
        max_length=MAX_BODY_TITLE,
        description="De 1 a 100 caracteres sin contar los espacios de los bordes.",
        examples=["Amanecer en Machu Picchu"],
    )
    items: list[MemoryItemRequest] = Field(
        max_length=MAX_BODY_ITEMS,
        description="En el orden del recuerdo (D37); hasta 10 fotos (RN-31).",
    )

    def choices(self) -> list[ItemChoice]:
        return [item.to_choice() for item in self.items]
