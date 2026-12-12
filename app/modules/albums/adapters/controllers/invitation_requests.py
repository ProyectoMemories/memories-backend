"""Esquemas de entrada de las invitaciones y los miembros (A3 y A3b, D96)."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.modules.albums.entities.album import AlbumRole


class InviteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Annotated[EmailStr, Field(max_length=254, examples=["ana@correo.com"])]
    # Solo editor o lector: el dueño es uno solo (RN-03, RN-28).
    role: Literal["editor", "viewer"]

    def album_role(self) -> AlbumRole:
        return AlbumRole(self.role)


class InvitationTokenRequest(BaseModel):
    """El token del enlace va en el cuerpo y no en la ruta: así no queda en los
    logs de acceso (design §9.1)."""

    model_config = ConfigDict(extra="forbid")

    # token_urlsafe(32) tiene 43 caracteres; el tope solo corta textos enormes.
    token: str = Field(min_length=1, max_length=200)


class MemberRoleRequest(BaseModel):
    """Cambiar el rol de un miembro (A3b, RN-69)."""

    model_config = ConfigDict(extra="forbid")

    # Solo editor o lector: el dueño es uno solo (RN-03).
    role: Literal["editor", "viewer"]

    def album_role(self) -> AlbumRole:
        return AlbumRole(self.role)
