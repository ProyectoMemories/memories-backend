"""Escenario de fotos compartido por los tests de A4a y A4b."""

import uuid
from typing import TYPE_CHECKING

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.use_cases.album_photos import (
    DeletePhoto,
    GetPhotoFile,
    ListPhotos,
    LocationParts,
    NewPhoto,
    PhotoChanges,
    UpdatePhoto,
    UploadPhoto,
)
from app.modules.albums.use_cases.arrange_photos import ArrangePhotos
from app.modules.albums.use_cases.photo_ports import PhotoView
from tests.modules.albums.use_cases.photo_fakes import JPEG, FakeInspector

if TYPE_CHECKING:  # conftest importa este archivo: solo para los tipos
    from tests.modules.albums.use_cases.conftest import Scene

NO_LOCATION = LocationParts()


class Photos:
    """El álbum de Scene con fotos: Victor dueño, Ana editora, Luis lector."""

    def __init__(self, scene: "Scene") -> None:
        kit = scene.kit
        self.scene = scene
        self.album = scene.album
        self.owner = scene.owner
        self.editor = scene.join("ana@ejemplo.pe", AlbumRole.EDITOR, "Ana")
        self.viewer = scene.join("luis@ejemplo.pe", AlbumRole.VIEWER, "Luis")
        self.gateway = kit.photos
        self.storage = kit.storage
        self.uow = kit.unit_of_work
        self.upload_case = UploadPhoto(
            kit.albums, self.gateway, self.storage, FakeInspector(), self.uow, kit.clock
        )
        self.list_case = ListPhotos(kit.albums, self.gateway)
        self.file_case = GetPhotoFile(kit.albums, self.gateway, self.storage)
        self.delete_case = DeletePhoto(kit.albums, self.gateway, self.storage, self.uow)
        self.arrange_case = ArrangePhotos(kit.albums, self.gateway, self.uow)
        self.update_case = UpdatePhoto(kit.albums, self.gateway, self.uow, kit.clock)

    def upload(
        self,
        user: uuid.UUID | None = None,
        data: bytes = JPEG,
        year: int = 2026,
        month: int = 3,
        day: int | None = 12,
        location: LocationParts = NO_LOCATION,
    ) -> PhotoView:
        return self.upload_case.execute(
            user or self.owner, self.album, NewPhoto(data, year, month, day, location)
        )

    def update(
        self, user: uuid.UUID, photo_id: uuid.UUID, changes: PhotoChanges
    ) -> PhotoView:
        return self.update_case.execute(user, self.album, photo_id, changes)
