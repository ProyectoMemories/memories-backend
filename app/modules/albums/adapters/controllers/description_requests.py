"""Entrada de las descripciones (A5): solo el texto.

El largo lo revisa la entidad sin los espacios de los bordes
(invalid_description, RN-36); el tope de aquí solo limita el cuerpo.
"""

from pydantic import BaseModel, ConfigDict, Field

MAX_BODY_TEXT = 4000  # deja pasar espacios de sobra; la entidad corta en 2000


class DescriptionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(
        max_length=MAX_BODY_TEXT,
        description="De 1 a 2000 caracteres sin contar los espacios de los bordes.",
        examples=["El día que llegamos llovió y aun así subimos."],
    )
