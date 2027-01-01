"""Entrada de las descripciones (A5): el texto y el orden de los sueltos (A5b).

El largo lo revisa la entidad sin los espacios de los bordes
(invalid_description, RN-36); el tope de aquí solo limita el cuerpo.
"""

import uuid

from pydantic import BaseModel, ConfigDict, Field

MAX_BODY_TEXT = 4000  # deja pasar espacios de sobra; la entidad corta en 2000
MAX_ARRANGED_TEXTS = 5000  # Pt4 de A5b: tope del cuerpo, como las fotos


class DescriptionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(
        max_length=MAX_BODY_TEXT,
        description="De 1 a 2000 caracteres sin contar los espacios de los bordes.",
        examples=["El día que llegamos llovió y aun así subimos."],
    )


class ArrangeTextsRequest(BaseModel):
    """Todos los textos sueltos del álbum, una vez cada uno, en el orden nuevo
    (RN-94)."""

    model_config = ConfigDict(extra="forbid")

    description_ids: list[uuid.UUID] = Field(
        min_length=1, max_length=MAX_ARRANGED_TEXTS
    )
