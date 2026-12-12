"""Casos de uso de los miembros (A3b: HU-13 a HU-16; RN-27, RN-69, RN-70, RN-78).

Sin acceso al álbum: 404 (D60); miembro sin permiso: 403 (D93). Cambiar el
rol, sacar y salir bloquean la fila del álbum: no se cruzan con una acción
de ese miembro que también la bloquea (design §10.4).
"""

import uuid

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    AlbumNotFoundError,
    MemberNotFoundError,
    OwnerCannotLeaveError,
    OwnerRoleFixedError,
)
from app.modules.albums.use_cases.invitation_mailer import InvitationMailer
from app.modules.albums.use_cases.member_ports import (
    AlbumMember,
    MemberGateway,
    PeopleDirectory,
)
from app.modules.albums.use_cases.owner_access import owner_access
from app.modules.albums.use_cases.ports import AlbumGateway
from app.shared.use_cases.ports import UnitOfWork


class ListMembers:
    def __init__(
        self, albums: AlbumGateway, members: MemberGateway, people: PeopleDirectory
    ) -> None:
        self._albums = albums
        self._members = members
        self._people = people

    def execute(self, user_id: uuid.UUID, album_id: uuid.UUID) -> list[AlbumMember]:
        """El dueño primero y después los miembros; los ve cualquier miembro."""
        access = self._albums.find_for_user(album_id, user_id)
        if access is None:
            raise AlbumNotFoundError
        owner = self._people.get(access.album.owner_id)
        # El dueño siempre existe: borrar su cuenta borra el álbum (RN-14).
        head = (
            []
            if owner is None
            else [
                AlbumMember(
                    owner.id,
                    owner.first_name,
                    owner.paternal_surname,
                    owner.username,
                    AlbumRole.OWNER,
                )
            ]
        )
        return head + self._members.list_of(album_id)


class ChangeMemberRole:
    def __init__(
        self, albums: AlbumGateway, members: MemberGateway, unit_of_work: UnitOfWork
    ) -> None:
        self._albums = albums
        self._members = members
        self._unit_of_work = unit_of_work

    def execute(
        self,
        user_id: uuid.UUID,
        album_id: uuid.UUID,
        member_id: uuid.UUID,
        role: AlbumRole,
    ) -> AlbumMember:
        access = owner_access(self._albums, album_id, user_id)
        # Un solo dueño (RN-03): ni deja de serlo ni se nombra otro.
        if member_id == access.album.owner_id or role is AlbumRole.OWNER:
            raise OwnerRoleFixedError
        member = self._members.get(album_id, member_id)
        if member is None:
            raise MemberNotFoundError
        if member.role is role:
            return member
        self._members.set_role(album_id, member_id, role)
        self._unit_of_work.commit()
        return AlbumMember(
            member.user_id,
            member.first_name,
            member.paternal_surname,
            member.username,
            role,
        )


class RemoveMember:
    def __init__(
        self, albums: AlbumGateway, members: MemberGateway, unit_of_work: UnitOfWork
    ) -> None:
        self._albums = albums
        self._members = members
        self._unit_of_work = unit_of_work

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, member_id: uuid.UUID
    ) -> None:
        """Pierde todo acceso; lo que subió se queda (RN-27). Idempotente."""
        access = owner_access(self._albums, album_id, user_id)
        if member_id == access.album.owner_id:
            raise OwnerCannotLeaveError
        self._members.remove(album_id, member_id)
        self._unit_of_work.commit()


class LeaveAlbum:
    def __init__(
        self,
        albums: AlbumGateway,
        members: MemberGateway,
        people: PeopleDirectory,
        mailer: InvitationMailer,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._albums = albums
        self._members = members
        self._people = people
        self._mailer = mailer
        self._unit_of_work = unit_of_work

    def execute(self, user_id: uuid.UUID, album_id: uuid.UUID) -> None:
        """Un editor o lector sale; el dueño recibe un correo (RN-70, P8)."""
        access = self._albums.find_for_user(album_id, user_id, for_update=True)
        if access is None:
            raise AlbumNotFoundError
        if access.role is AlbumRole.OWNER:
            raise OwnerCannotLeaveError
        self._members.remove(album_id, user_id)
        self._unit_of_work.commit()
        owner = self._people.get(access.album.owner_id)
        member = self._people.get(user_id)
        if owner is not None and member is not None:
            self._mailer.left(owner, member, access.album.name)
