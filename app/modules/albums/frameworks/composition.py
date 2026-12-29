"""Composición de albums: conecta cada puerto con su adaptador, por petición."""

from collections.abc import Callable

from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.album_gateway import SqlAlbumGateway
from app.modules.albums.adapters.gateways.description_gateway import (
    SqlDescriptionGateway,
)
from app.modules.albums.adapters.gateways.invitation_gateway import (
    SqlInvitationGateway,
)
from app.modules.albums.adapters.gateways.member_gateway import (
    SqlMemberGateway,
    SqlPeopleDirectory,
)
from app.modules.albums.adapters.gateways.memory_source_gateway import (
    SqlMemorySourceGateway,
)
from app.modules.albums.adapters.gateways.photo_gateway import SqlPhotoGateway
from app.modules.albums.adapters.gateways.tag_gateway import SqlTagGateway
from app.modules.albums.adapters.services.pillow_photo_inspector import (
    PillowPhotoInspector,
)
from app.modules.albums.adapters.services.secret_invitation_tokens import (
    SecretInvitationTokens,
)
from app.modules.albums.frameworks.places import PlaceServices
from app.modules.albums.use_cases.accept_invitation import (
    AcceptInvitation,
    PreviewInvitation,
)
from app.modules.albums.use_cases.album_cover import (
    CoverChanger,
    GetCover,
    RemoveCover,
    SetCoverPhoto,
    UploadCover,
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
from app.modules.albums.use_cases.album_photos import (
    DeletePhoto,
    GetPhotoFile,
    ListPhotos,
    UpdatePhoto,
    UploadPhoto,
)
from app.modules.albums.use_cases.album_tags import AddAlbumTag, RemoveAlbumTag
from app.modules.albums.use_cases.arrange_photos import ArrangePhotos
from app.modules.albums.use_cases.arrange_texts import ArrangeTexts
from app.modules.albums.use_cases.change_description import ChangeDescription
from app.modules.albums.use_cases.create_album import CreateAlbum
from app.modules.albums.use_cases.delete_album import DeleteAlbum
from app.modules.albums.use_cases.delete_description import DeleteDescription
from app.modules.albums.use_cases.get_album import GetAlbum
from app.modules.albums.use_cases.invitation_mailer import InvitationMailer
from app.modules.albums.use_cases.invite_member import InviteMember
from app.modules.albums.use_cases.list_descriptions import ListDescriptions
from app.modules.albums.use_cases.list_my_albums import ListMyAlbums
from app.modules.albums.use_cases.memory_sources import MemorySources
from app.modules.albums.use_cases.photo_ports import PhotoInspector, PhotoStorage
from app.modules.albums.use_cases.ports import MemoryCounter
from app.modules.albums.use_cases.search_places import ReversePlace, SearchPlaces
from app.modules.albums.use_cases.set_photo_description import SetPhotoDescription
from app.modules.albums.use_cases.update_album import UpdateAlbum
from app.modules.albums.use_cases.write_description import WriteDescription
from app.shared.adapters.sql_unit_of_work import SqlUnitOfWork
from app.shared.entities.clock import Clock, utc_now
from app.shared.use_cases.ports import EmailSender


class AlbumsUseCaseFactory:
    """Interactores de una petición; implementa AlbumsUseCases (controllers)."""

    def __init__(
        self,
        session: Session,
        clock: Clock,
        tokens: SecretInvitationTokens,
        mailer: InvitationMailer,
        storage: PhotoStorage,
        inspector: PhotoInspector,
        places: PlaceServices,
        memories: MemoryCounter,
    ) -> None:
        self._places = places
        self._memories = memories
        self._session = session
        self._albums = SqlAlbumGateway(session)
        self._photos = SqlPhotoGateway(session)
        self._descriptions = SqlDescriptionGateway(session)
        self._storage = storage
        self._inspector = inspector
        self._tags = SqlTagGateway(session)
        self._members = SqlMemberGateway(session)
        self._invitations = SqlInvitationGateway(session)
        self._people = SqlPeopleDirectory(session)
        self._unit_of_work = SqlUnitOfWork(session)
        self._clock = clock
        self._tokens = tokens
        self._mailer = mailer

    def create_album(self) -> CreateAlbum:
        return CreateAlbum(self._albums, self._unit_of_work, self._clock)

    def list_my_albums(self) -> ListMyAlbums:
        return ListMyAlbums(self._albums)

    def get_album(self) -> GetAlbum:
        return GetAlbum(self._albums, self._tags, self._descriptions, self._memories)

    def update_album(self) -> UpdateAlbum:
        return UpdateAlbum(
            self._albums,
            self._tags,
            self._descriptions,
            self._unit_of_work,
            self._memories,
        )

    def delete_album(self) -> DeleteAlbum:
        return DeleteAlbum(
            self._albums, self._photos, self._storage, self._unit_of_work
        )

    def add_album_tag(self) -> AddAlbumTag:
        return AddAlbumTag(self._albums, self._tags, self._unit_of_work)

    def remove_album_tag(self) -> RemoveAlbumTag:
        return RemoveAlbumTag(self._albums, self._tags, self._unit_of_work)

    def invite_member(self) -> InviteMember:
        return InviteMember(
            self._albums,
            self._members,
            self._invitations,
            self._people,
            self._tokens,
            self._mailer,
            self._unit_of_work,
            self._clock,
        )

    def list_invitations(self) -> ListInvitations:
        return ListInvitations(self._albums, self._invitations, self._clock)

    def revoke_invitation(self) -> RevokeInvitation:
        return RevokeInvitation(
            self._albums, self._invitations, self._unit_of_work, self._clock
        )

    def preview_invitation(self) -> PreviewInvitation:
        return PreviewInvitation(
            self._invitations, self._tokens, self._people, self._clock
        )

    def accept_invitation(self) -> AcceptInvitation:
        return AcceptInvitation(
            self._albums,
            self._members,
            self._invitations,
            self._people,
            self._tokens,
            self._mailer,
            self._unit_of_work,
            self._clock,
        )

    def list_members(self) -> ListMembers:
        return ListMembers(self._albums, self._members, self._people)

    def change_member_role(self) -> ChangeMemberRole:
        return ChangeMemberRole(self._albums, self._members, self._unit_of_work)

    def remove_member(self) -> RemoveMember:
        return RemoveMember(self._albums, self._members, self._unit_of_work)

    def leave_album(self) -> LeaveAlbum:
        return LeaveAlbum(
            self._albums,
            self._members,
            self._people,
            self._mailer,
            self._unit_of_work,
        )

    def upload_photo(self) -> UploadPhoto:
        return UploadPhoto(
            self._albums,
            self._photos,
            self._storage,
            self._inspector,
            self._unit_of_work,
            self._clock,
        )

    def list_photos(self) -> ListPhotos:
        return ListPhotos(self._albums, self._photos)

    def get_photo_file(self) -> GetPhotoFile:
        return GetPhotoFile(self._albums, self._photos, self._storage)

    def delete_photo(self) -> DeletePhoto:
        return DeletePhoto(
            self._albums, self._photos, self._storage, self._unit_of_work
        )

    def arrange_photos(self) -> ArrangePhotos:
        return ArrangePhotos(self._albums, self._photos, self._unit_of_work)

    def update_photo(self) -> UpdatePhoto:
        return UpdatePhoto(self._albums, self._photos, self._unit_of_work, self._clock)

    def write_description(self) -> WriteDescription:
        return WriteDescription(
            self._albums, self._descriptions, self._unit_of_work, self._clock
        )

    def list_descriptions(self) -> ListDescriptions:
        return ListDescriptions(self._albums, self._descriptions)

    def arrange_texts(self) -> ArrangeTexts:
        return ArrangeTexts(self._albums, self._descriptions, self._unit_of_work)

    def set_photo_description(self) -> SetPhotoDescription:
        return SetPhotoDescription(
            self._albums,
            self._photos,
            self._descriptions,
            self._unit_of_work,
            self._clock,
        )

    def change_description(self) -> ChangeDescription:
        return ChangeDescription(
            self._albums, self._photos, self._descriptions, self._unit_of_work
        )

    def delete_description(self) -> DeleteDescription:
        return DeleteDescription(self._albums, self._descriptions, self._unit_of_work)

    def search_places(self) -> SearchPlaces:
        self._release_connection()
        places = self._places
        return SearchPlaces(places.geocoder, places.cache, places.turns)

    def reverse_place(self) -> ReversePlace:
        self._release_connection()
        places = self._places
        return ReversePlace(places.geocoder, places.cache, places.turns)

    def _release_connection(self) -> None:
        """Buscar lugares no usa la base y puede tardar segundos (turno y
        Nominatim): la conexión que tomó la autenticación vuelve al pool antes
        de esperar, para no dejar al resto de la API sin conexiones."""
        self._session.close()

    def set_cover_photo(self) -> SetCoverPhoto:
        return SetCoverPhoto(self._albums, self._photos, self._cover_changer())

    def upload_cover(self) -> UploadCover:
        return UploadCover(
            self._albums, self._storage, self._inspector, self._cover_changer()
        )

    def remove_cover(self) -> RemoveCover:
        return RemoveCover(self._albums, self._cover_changer())

    def get_cover(self) -> GetCover:
        return GetCover(self._albums, self._photos, self._storage)

    def _cover_changer(self) -> CoverChanger:
        return CoverChanger(
            self._albums,
            self._tags,
            self._descriptions,
            self._storage,
            self._unit_of_work,
            self._memories,
        )


class AlbumsModule:
    def __init__(
        self,
        web_app_origin: str,
        storage: PhotoStorage,
        places: PlaceServices,
        memory_counters: Callable[[Session], MemoryCounter],
        clock: Clock = utc_now,
    ) -> None:
        # El enlace de la invitación abre la app web (D65).
        self._web_app_origin = web_app_origin
        self._storage = storage
        self._places = places
        # Cuenta los recuerdos con la sesión de la petición (lo da main.py).
        self._memory_counters = memory_counters
        self._clock = clock
        self._tokens = SecretInvitationTokens()
        self._inspector = PillowPhotoInspector()

    def memory_sources(self, session: Session) -> MemorySources:
        """Lo que memories lee de un álbum, con la sesión de quien lo pide
        (design de M1 §4)."""
        return MemorySources(
            SqlAlbumGateway(session), SqlMemorySourceGateway(session), self._storage
        )

    def use_cases(
        self, session: Session, email_sender: EmailSender
    ) -> AlbumsUseCaseFactory:
        """email_sender es el diferido de la petición: los correos salen
        después de responder (D74)."""
        mailer = InvitationMailer(email_sender, self._web_app_origin)
        return AlbumsUseCaseFactory(
            session,
            self._clock,
            self._tokens,
            mailer,
            self._storage,
            self._inspector,
            self._places,
            self._memory_counters(session),
        )
