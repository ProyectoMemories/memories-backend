"""Casos de uso de la portada del álbum (A4a, HU-20, RN-23, RN-24, D98).

Solo el dueño la cambia; cualquier miembro la ve. La imagen subida que se
reemplaza se borra de S3 después de confirmar (D97).
"""

import uuid
from dataclasses import replace

from app.modules.albums.entities.album import AlbumCover
from app.modules.albums.entities.errors import CoverNotFoundError
from app.modules.albums.entities.photo import check_photo_size, cover_upload_key
from app.modules.albums.use_cases.description_ports import DescriptionGateway
from app.modules.albums.use_cases.get_album import album_detail
from app.modules.albums.use_cases.owner_access import member_access, owner_access
from app.modules.albums.use_cases.photo_access import (
    delete_files_quietly,
    find_photo,
)
from app.modules.albums.use_cases.photo_ports import (
    PhotoGateway,
    PhotoInspector,
    PhotoStorage,
    StoredFile,
)
from app.modules.albums.use_cases.ports import (
    AlbumAccess,
    AlbumDetail,
    AlbumGateway,
    MemoryCounter,
    TagGateway,
)
from app.shared.use_cases.ports import UnitOfWork


class CoverChanger:
    """Lo común a elegir, subir y quitar la portada."""

    def __init__(
        self,
        albums: AlbumGateway,
        tags: TagGateway,
        descriptions: DescriptionGateway,
        storage: PhotoStorage,
        unit_of_work: UnitOfWork,
        memories: MemoryCounter,
    ) -> None:
        self._albums = albums
        self._tags = tags
        self._descriptions = descriptions
        self._storage = storage
        self._unit_of_work = unit_of_work
        self._memories = memories

    def apply(
        self, access: AlbumAccess, user_id: uuid.UUID, cover: AlbumCover | None
    ) -> AlbumDetail:
        return self.present(self.save(access, cover), user_id)

    def save(self, access: AlbumAccess, cover: AlbumCover | None) -> AlbumAccess:
        """Guarda y confirma; después borra de S3 la imagen subida que se
        reemplazó (D97)."""
        old = access.album.cover
        self._albums.set_cover(access.album.id, cover)
        self._unit_of_work.commit()
        if old is not None and old.upload_key is not None:
            delete_files_quietly(self._storage, [old.upload_key])
        return AlbumAccess(replace(access.album, cover=cover), access.role)

    def present(self, access: AlbumAccess, user_id: uuid.UUID) -> AlbumDetail:
        return album_detail(
            access, user_id, self._tags, self._descriptions, self._memories
        )


class SetCoverPhoto:
    def __init__(
        self, albums: AlbumGateway, photos: PhotoGateway, changer: CoverChanger
    ) -> None:
        self._albums = albums
        self._photos = photos
        self._changer = changer

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, photo_id: uuid.UUID
    ) -> AlbumDetail:
        access = owner_access(self._albums, album_id, user_id)
        photo = find_photo(self._photos, access.album.id, photo_id)
        return self._changer.apply(access, user_id, AlbumCover(photo_id=photo.id))


class UploadCover:
    def __init__(
        self,
        albums: AlbumGateway,
        storage: PhotoStorage,
        inspector: PhotoInspector,
        changer: CoverChanger,
    ) -> None:
        self._albums = albums
        self._storage = storage
        self._inspector = inspector
        self._changer = changer

    def execute(
        self, user_id: uuid.UUID, album_id: uuid.UUID, data: bytes
    ) -> AlbumDetail:
        # Sin bloquear mientras sube a S3; se bloquea al cambiar la portada.
        owner_access(self._albums, album_id, user_id, for_update=False)
        check_photo_size(len(data))
        facts = self._inspector.inspect(data)  # mismas reglas que una foto (P3)
        key = cover_upload_key(album_id)
        self._storage.put(key, self._inspector.clean(data), facts.photo_type.value)
        try:
            access = owner_access(self._albums, album_id, user_id)
            saved = self._changer.save(access, AlbumCover(upload_key=key))
        except Exception:
            # Sin confirmar, la imagen nueva sobra. Ya confirmada, está en uso
            # y nunca se borra (D97).
            delete_files_quietly(self._storage, [key])
            raise
        return self._changer.present(saved, user_id)


class RemoveCover:
    def __init__(self, albums: AlbumGateway, changer: CoverChanger) -> None:
        self._albums = albums
        self._changer = changer

    def execute(self, user_id: uuid.UUID, album_id: uuid.UUID) -> None:
        access = owner_access(self._albums, album_id, user_id)
        if access.album.cover is not None:
            self._changer.apply(access, user_id, None)


class GetCover:
    def __init__(
        self, albums: AlbumGateway, photos: PhotoGateway, storage: PhotoStorage
    ) -> None:
        self._albums = albums
        self._photos = photos
        self._storage = storage

    def execute(self, user_id: uuid.UUID, album_id: uuid.UUID) -> StoredFile:
        access = member_access(self._albums, album_id, user_id)
        cover = access.album.cover
        if cover is not None and cover.photo_id is not None:
            photo = find_photo(self._photos, access.album.id, cover.photo_id)
            return self._storage.get(photo.file_key)
        if cover is not None and cover.upload_key is not None:
            return self._storage.get(cover.upload_key)
        raise CoverNotFoundError
