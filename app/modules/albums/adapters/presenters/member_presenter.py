"""Miembros del álbum → respuestas (A3b). Nunca el correo (RN-78)."""

import uuid

from pydantic import BaseModel, Field

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.use_cases.member_ports import AlbumMember


class MemberResponse(BaseModel):
    user_id: uuid.UUID
    first_name: str
    paternal_surname: str
    username: str
    role: AlbumRole = Field(description="owner, editor o viewer (RN-03).")


class MemberListResponse(BaseModel):
    items: list[MemberResponse] = Field(
        description="El dueño primero; después los miembros por nombre."
    )


def present_member(member: AlbumMember) -> MemberResponse:
    return MemberResponse(
        user_id=member.user_id,
        first_name=member.first_name,
        paternal_surname=member.paternal_surname,
        username=member.username,
        role=member.role,
    )


def present_members(members: list[AlbumMember]) -> MemberListResponse:
    return MemberListResponse(items=[present_member(m) for m in members])
