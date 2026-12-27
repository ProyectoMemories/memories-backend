"""Esquemas de salida de las descripciones (A5)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class DescriptionAuthorResponse(BaseModel):
    """Quién lo escribió, sin su correo (RN-78)."""

    first_name: str
    paternal_surname: str
    username: str


class DescriptionResponse(BaseModel):
    id: uuid.UUID
    photo_id: uuid.UUID | None = Field(
        description="La foto de este texto; null si es suelto (D34)."
    )
    text: str = Field(description="De 1 a 2000 caracteres (RN-36).")
    written_by: DescriptionAuthorResponse | None = Field(
        description=(
            'null si la cuenta ya no existe (RN-15): la app muestra "Escrito por '
            'una cuenta eliminada".'
        )
    )
    created_at: datetime
    updated_at: datetime
    can_change: bool = Field(
        description=(
            "Si tú puedes cambiarlo: en uno suelto, si lo escribiste (RN-90); en "
            "el de una foto, si puedes ponerle otro texto con PUT (RN-91)."
        )
    )
    can_delete: bool = Field(
        description="Si tú puedes borrarlo: su autor o el dueño (RN-54)."
    )


class DescriptionPageResponse(BaseModel):
    items: list[DescriptionResponse]
    next_cursor: str | None = Field(
        description=(
            "Texto opaco para pedir la página siguiente (se manda tal cual en "
            "cursor); null en la última."
        )
    )
