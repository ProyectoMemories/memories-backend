"""Esquemas de salida de auth."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.auth.entities.user import AccountStatus


class UserResponse(BaseModel):
    id: uuid.UUID
    username: str
    email: str
    status: AccountStatus


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 (es el tipo, no un secreto)
    expires_in: int = Field(description="Segundos que dura el token de acceso.")
    refresh_token: str | None = Field(
        default=None,
        description="Solo en Android. En web viaja en una cookie httpOnly.",
    )


class PrivacyPolicyResponse(BaseModel):
    version: str = Field(description="La versión que se guarda al aceptarla (RN-50).")
    text: str = Field(
        description="Markdown sencillo: títulos, párrafos, listas y negritas."
    )


class AccountResponse(BaseModel):
    id: uuid.UUID
    username: str
    email: str
    first_name: str
    paternal_surname: str
    maternal_surname: str | None
    status: AccountStatus
    is_superuser: bool
    created_at: datetime


class AccountPageResponse(BaseModel):
    items: list[AccountResponse]
    next_cursor: uuid.UUID | None = Field(
        description="Pásalo como cursor para la página siguiente; null en la última."
    )
