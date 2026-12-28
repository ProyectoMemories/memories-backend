"""Dobles de albums para probar los interactores sin base de datos."""

import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from app.modules.albums.entities.album import (
    Album,
    AlbumCover,
    AlbumDates,
    AlbumRole,
    Category,
)
from app.modules.albums.entities.errors import AlbumNameTakenError
from app.modules.albums.entities.invitation import Invitation
from app.modules.albums.entities.tag import AlbumTag, TagName
from app.modules.albums.use_cases.accept_invitation import (
    AcceptInvitation,
    PreviewInvitation,
)
from app.modules.albums.use_cases.album_invitations import (
    ListInvitations,
    RevokeInvitation,
)
from app.modules.albums.use_cases.album_members import (
    ChangeMemberRole,
    LeaveAlbum,
    ListMembers,
    RemoveMember,
)
from app.modules.albums.use_cases.album_tags import AddAlbumTag, RemoveAlbumTag
from app.modules.albums.use_cases.create_album import CreateAlbum, NewAlbum
from app.modules.albums.use_cases.delete_album import DeleteAlbum
from app.modules.albums.use_cases.get_album import GetAlbum
from app.modules.albums.use_cases.invitation_mailer import InvitationMailer
from app.modules.albums.use_cases.invite_member import InviteMember
from app.modules.albums.use_cases.list_my_albums import ListMyAlbums
from app.modules.albums.use_cases.member_ports import (
    AlbumMember,
    FoundInvitation,
    Person,
)
from app.modules.albums.use_cases.ports import AlbumAccess, AlbumListItem, AlbumOwner
from app.modules.albums.use_cases.update_album import UpdateAlbum
from app.shared.use_cases.ports import EmailMessage
from tests.modules.albums.use_cases.description_fakes import FakeDescriptionGateway
from tests.modules.albums.use_cases.photo_fakes import (
    FakePhotoGateway,
    FakePhotoStorage,
)
from tests.modules.albums.use_cases.photo_scene import Photos

NOW = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)


class FakeAlbumGateway:
    """Cumple AlbumGateway (lo comprueba mypy al pasarlo a los interactores)."""

    def __init__(self) -> None:
        self.albums: dict[uuid.UUID, Album] = {}
        self.members: dict[tuple[uuid.UUID, uuid.UUID], AlbumRole] = {}
        self.locked: list[uuid.UUID] = []
        self.people: FakePeople | None = None  # para el dueño en la lista

    def add(self, album: Album) -> None:
        if self.owner_has_name(album.owner_id, album.name):
            raise AlbumNameTakenError
        self.albums[album.id] = album

    def find_for_user(
        self, album_id: uuid.UUID, user_id: uuid.UUID, *, for_update: bool = False
    ) -> AlbumAccess | None:
        album = self.albums.get(album_id)
        if album is None:
            return None
        role = (
            AlbumRole.OWNER
            if album.owner_id == user_id
            else self.members.get((album_id, user_id))
        )
        if role is None:
            return None
        if for_update:
            self.locked.append(album_id)
        return AlbumAccess(album, role)

    def owner_has_name(
        self, owner_id: uuid.UUID, name: str, *, except_id: uuid.UUID | None = None
    ) -> bool:
        return any(
            a.owner_id == owner_id
            and a.name.lower() == name.lower()
            and a.id != except_id
            for a in self.albums.values()
        )

    def list_for_user(
        self, user_id: uuid.UUID, limit: int, before: uuid.UUID | None
    ) -> list[AlbumListItem]:
        found = [
            AlbumListItem(access.album, access.role, self._owner(access.album))
            for album_id in sorted(self.albums, reverse=True)
            if (before is None or album_id < before)
            and (access := self.find_for_user(album_id, user_id)) is not None
        ]
        return found[:limit]

    def _owner(self, album: Album) -> AlbumOwner:
        person = self.people.get(album.owner_id) if self.people else None
        if person is None:
            return AlbumOwner("Sin", "Nombre", "sin.nombre")
        return AlbumOwner(person.first_name, person.paternal_surname, person.username)

    def save(self, album: Album) -> Album:
        assert self.albums[album.id].owner_id == album.owner_id
        saved = replace(album, updated_at=album.updated_at + timedelta(minutes=1))
        self.albums[album.id] = saved
        return saved

    def delete(self, album_id: uuid.UUID, owner_id: uuid.UUID) -> None:
        if self.albums[album_id].owner_id == owner_id:
            self.albums.pop(album_id)

    def set_cover(self, album_id: uuid.UUID, cover: AlbumCover | None) -> None:
        self.albums[album_id] = replace(self.albums[album_id], cover=cover)


class FakeTagGateway:
    """Cumple TagGateway: etiquetas por álbum, como album_tag."""

    def __init__(self) -> None:
        self.by_album: dict[uuid.UUID, dict[str, AlbumTag]] = {}
        self.removed_with: list[uuid.UUID | None] = []  # added_by de cada remove

    def tags_of(self, album_id: uuid.UUID) -> list[AlbumTag]:
        tags = self.by_album.get(album_id, {})
        return [tags[name] for name in sorted(tags)]

    def add(self, album_id: uuid.UUID, name: TagName, added_by: uuid.UUID) -> None:
        tags = self.by_album.setdefault(album_id, {})
        tags.setdefault(name.value, AlbumTag(name, added_by))

    def remove(
        self, album_id: uuid.UUID, name: TagName, *, added_by: uuid.UUID | None = None
    ) -> None:
        self.removed_with.append(added_by)
        tags = self.by_album.get(album_id, {})
        tag = tags.get(name.value)
        if tag is not None and (added_by is None or tag.added_by == added_by):
            tags.pop(name.value)


class FakeInvitationGateway:
    """Cumple InvitationGateway: las invitaciones con el hash de su token."""

    def __init__(self, albums: FakeAlbumGateway) -> None:
        self._albums = albums
        self.saved: dict[uuid.UUID, Invitation] = {}
        self.hashes: dict[str, uuid.UUID] = {}
        self.locked: list[str] = []

    def add(self, invitation: Invitation, token_hash: str) -> None:
        self.saved[invitation.id] = invitation
        self.hashes[token_hash] = invitation.id

    def get(self, album_id: uuid.UUID, invitation_id: uuid.UUID) -> Invitation | None:
        found = self.saved.get(invitation_id)
        return found if found is not None and found.album_id == album_id else None

    def pending_of(self, album_id: uuid.UUID, now: datetime) -> list[Invitation]:
        pending = [
            i
            for i in self.saved.values()
            if i.album_id == album_id and i.is_pending(now)
        ]
        return sorted(pending, key=lambda i: i.id, reverse=True)

    def revoke_pending_to(self, album_id: uuid.UUID, email: str, now: datetime) -> None:
        for invitation in self.pending_of(album_id, now):
            if invitation.email == email:
                self.revoke(invitation.id, now)

    def revoke(self, invitation_id: uuid.UUID, now: datetime) -> None:
        self.saved[invitation_id] = replace(self.saved[invitation_id], revoked_at=now)

    def find_by_token_hash(
        self, token_hash: str, *, for_update: bool = False
    ) -> FoundInvitation | None:
        invitation_id = self.hashes.get(token_hash)
        if invitation_id is None:
            return None
        if for_update:
            self.locked.append(token_hash)
        invitation = self.saved[invitation_id]
        album = self._albums.albums[invitation.album_id]
        return FoundInvitation(invitation, album.name, album.owner_id)

    def mark_used(self, invitation: Invitation) -> None:
        self.saved[invitation.id] = invitation


class FakeMemberGateway:
    """Cumple MemberGateway sobre los miembros de FakeAlbumGateway."""

    def __init__(self, albums: FakeAlbumGateway, people: "FakePeople") -> None:
        self._albums = albums
        self._people = people

    def count(self, album_id: uuid.UUID) -> int:
        return sum(1 for album, _ in self._albums.members if album == album_id)

    def has_email(self, album_id: uuid.UUID, email: str) -> bool:
        return any(
            album == album_id and self._people.email_of(user) == email.lower()
            for album, user in self._albums.members
        )

    def add(self, album_id: uuid.UUID, user_id: uuid.UUID, role: AlbumRole) -> None:
        self._albums.members.setdefault((album_id, user_id), role)

    def list_of(self, album_id: uuid.UUID) -> list[AlbumMember]:
        found = [
            member
            for album, user in self._albums.members
            if album == album_id and (member := self.get(album, user)) is not None
        ]
        return sorted(
            found,
            key=lambda m: (
                m.first_name.lower(),
                m.paternal_surname.lower(),
                m.username,
            ),
        )

    def get(self, album_id: uuid.UUID, user_id: uuid.UUID) -> AlbumMember | None:
        role = self._albums.members.get((album_id, user_id))
        person = self._people.get(user_id)
        if role is None or person is None:
            return None
        return AlbumMember(
            user_id, person.first_name, person.paternal_surname, person.username, role
        )

    def set_role(
        self, album_id: uuid.UUID, user_id: uuid.UUID, role: AlbumRole
    ) -> None:
        assert (album_id, user_id) in self._albums.members
        self._albums.members[(album_id, user_id)] = role

    def remove(self, album_id: uuid.UUID, user_id: uuid.UUID) -> None:
        self._albums.members.pop((album_id, user_id), None)


class FakePeople:
    """Cumple PeopleDirectory."""

    def __init__(self) -> None:
        self.people: dict[uuid.UUID, Person] = {}

    def register(self, email: str, first_name: str = "Ana") -> uuid.UUID:
        user_id = uuid.uuid4()
        self.people[user_id] = Person(
            user_id, first_name, "Pérez", first_name.lower(), email
        )
        return user_id

    def email_of(self, user_id: uuid.UUID) -> str | None:
        person = self.people.get(user_id)
        return person.email.lower() if person else None

    def get(self, user_id: uuid.UUID) -> Person | None:
        return self.people.get(user_id)


class FakeTokens:
    """Cumple InvitationTokens con tokens predecibles."""

    def __init__(self) -> None:
        self.issued = 0

    def new(self) -> tuple[str, str]:
        self.issued += 1
        token = f"token-{self.issued}"
        return token, self.hash(token)

    def hash(self, token: str) -> str:
        return f"hash:{token}"


class FakeEmailSender:
    def __init__(self) -> None:
        self.sent: list[EmailMessage] = []

    def send(self, message: EmailMessage) -> None:
        self.sent.append(message)


class FakeUnitOfWork:
    def __init__(self) -> None:
        self.commits = 0

    def commit(self) -> None:
        self.commits += 1


class FakeMemoryCounter:
    """Cumple MemoryCounter: los recuerdos los cuenta memories."""

    def __init__(self) -> None:
        self.counts: dict[uuid.UUID, int] = {}

    def count_in_album(self, album_id: uuid.UUID) -> int:
        return self.counts.get(album_id, 0)


class AlbumsKit:
    def __init__(self) -> None:
        self.albums = FakeAlbumGateway()
        self.tags = FakeTagGateway()
        self.unit_of_work = FakeUnitOfWork()
        self.now = NOW
        self.clock = lambda: self.now
        self.people = FakePeople()
        self.albums.people = self.people
        self.invitations = FakeInvitationGateway(self.albums)
        self.members = FakeMemberGateway(self.albums, self.people)
        self.tokens = FakeTokens()
        self.emails = FakeEmailSender()
        self.mailer = InvitationMailer(self.emails, "http://localhost:3000")
        self.photos = FakePhotoGateway(self.people)
        self.storage = FakePhotoStorage()
        self.descriptions = FakeDescriptionGateway(self.people)
        self.photos.descriptions = self.descriptions
        self.memories = FakeMemoryCounter()

    def create_album(self) -> CreateAlbum:
        return CreateAlbum(self.albums, self.unit_of_work, self.clock)

    def list_my_albums(self) -> ListMyAlbums:
        return ListMyAlbums(self.albums)

    def get_album(self) -> GetAlbum:
        return GetAlbum(self.albums, self.tags, self.descriptions, self.memories)

    def update_album(self) -> UpdateAlbum:
        return UpdateAlbum(
            self.albums, self.tags, self.descriptions, self.unit_of_work, self.memories
        )

    def delete_album(self) -> DeleteAlbum:
        return DeleteAlbum(self.albums, self.photos, self.storage, self.unit_of_work)

    def add_album_tag(self) -> AddAlbumTag:
        return AddAlbumTag(self.albums, self.tags, self.unit_of_work)

    def remove_album_tag(self) -> RemoveAlbumTag:
        return RemoveAlbumTag(self.albums, self.tags, self.unit_of_work)

    def invite_member(self) -> InviteMember:
        return InviteMember(
            self.albums,
            self.members,
            self.invitations,
            self.people,
            self.tokens,
            self.mailer,
            self.unit_of_work,
            self.clock,
        )

    def list_invitations(self) -> ListInvitations:
        return ListInvitations(self.albums, self.invitations, self.clock)

    def preview_invitation(self) -> PreviewInvitation:
        return PreviewInvitation(self.invitations, self.tokens, self.people, self.clock)

    def accept_invitation(self) -> AcceptInvitation:
        return AcceptInvitation(
            self.albums,
            self.members,
            self.invitations,
            self.people,
            self.tokens,
            self.mailer,
            self.unit_of_work,
            self.clock,
        )

    def revoke_invitation(self) -> RevokeInvitation:
        return RevokeInvitation(
            self.albums, self.invitations, self.unit_of_work, self.clock
        )

    def list_members(self) -> ListMembers:
        return ListMembers(self.albums, self.members, self.people)

    def change_member_role(self) -> ChangeMemberRole:
        return ChangeMemberRole(self.albums, self.members, self.unit_of_work)

    def remove_member(self) -> RemoveMember:
        return RemoveMember(self.albums, self.members, self.unit_of_work)

    def leave_album(self) -> LeaveAlbum:
        return LeaveAlbum(
            self.albums, self.members, self.people, self.mailer, self.unit_of_work
        )


@pytest.fixture
def kit() -> AlbumsKit:
    return AlbumsKit()


OWNER_EMAIL = "victor@ejemplo.pe"


class Scene:
    """Un álbum de Victor y lo que hace falta para invitar."""

    def __init__(self, kit: AlbumsKit) -> None:
        self.kit = kit
        self.owner = kit.people.register(OWNER_EMAIL, "Victor")
        new = NewAlbum(
            "Viaje a Cusco", Category.of_custom("Viajes"), None, AlbumDates()
        )
        self.album = kit.create_album().execute(self.owner, new).album.id

    def invite(
        self,
        email: str = "ana@ejemplo.pe",
        role: AlbumRole = AlbumRole.EDITOR,
        by: uuid.UUID | None = None,
    ) -> None:
        user = by or self.owner
        user_email = self.kit.people.email_of(user) or "x@ejemplo.pe"
        self.kit.invite_member().execute(user, user_email, self.album, email, role)

    def join(
        self, email: str, role: AlbumRole = AlbumRole.VIEWER, first_name: str = "Ana"
    ) -> uuid.UUID:
        user = self.kit.people.register(email, first_name)
        self.kit.albums.members[(self.album, user)] = role
        return user

    def pending(self) -> list[tuple[str, AlbumRole]]:
        found = self.kit.list_invitations().execute(self.owner, self.album)
        return [(i.email, i.role) for i in found]


@pytest.fixture
def scene(kit: AlbumsKit) -> Scene:
    return Scene(kit)


@pytest.fixture
def photos(scene: Scene) -> Photos:
    """El álbum de Scene con un editor, un lector y fotos en memoria (A4a)."""
    return Photos(scene)
