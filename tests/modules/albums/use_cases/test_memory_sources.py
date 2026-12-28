"""MemorySources: lo que memories toma de un álbum (spec memories, design §4).

Victor es el dueño, Ana editora y Luis lector (photo_scene.Photos).
Reglas: RN-05, RN-60; D60, RNF-02.
"""

import uuid
from collections.abc import Collection

import pytest

from app.modules.albums.entities.errors import AlbumNotFoundError
from app.modules.albums.use_cases.memory_sources import (
    MemorySources,
    SourcePhoto,
    SourceText,
)
from app.modules.albums.use_cases.set_photo_description import SetPhotoDescription
from app.modules.albums.use_cases.write_description import WriteDescription
from tests.modules.albums.use_cases.conftest import AlbumsKit
from tests.modules.albums.use_cases.photo_scene import Photos


class FakeMemorySourceGateway:
    """Cumple MemorySourceGateway sobre los dobles de fotos y textos."""

    def __init__(self, kit: AlbumsKit) -> None:
        self._kit = kit

    def photos_with_text(
        self, album_id: uuid.UUID, photo_ids: Collection[uuid.UUID]
    ) -> list[SourcePhoto]:
        found = []
        for photo_id in photo_ids:
            photo = self._kit.photos.find(album_id, photo_id)
            if photo is None:
                continue
            text = self._kit.descriptions.of_photo(album_id, photo_id)
            found.append(
                SourcePhoto(
                    photo.id,
                    photo.file_key,
                    text.id if text else None,
                    text.text if text else None,
                )
            )
        return found

    def standalone_texts(
        self, album_id: uuid.UUID, description_ids: Collection[uuid.UUID]
    ) -> list[SourceText]:
        found = []
        for description_id in description_ids:
            text = self._kit.descriptions.find(album_id, description_id)
            if text is not None and text.photo_id is None:
                found.append(SourceText(text.id, text.text))
        return found


@pytest.fixture
def sources(photos: Photos) -> MemorySources:
    kit = photos.scene.kit
    return MemorySources(kit.albums, FakeMemorySourceGateway(kit), kit.storage)


def test_el_rol_de_cada_miembro(photos: Photos, sources: MemorySources) -> None:
    assert sources.role(photos.album, photos.owner) == "owner"
    assert sources.role(photos.album, photos.editor) == "editor"
    assert sources.role(photos.album, photos.viewer) == "viewer"


def test_de_afuera_no_encuentra_el_album(
    photos: Photos, sources: MemorySources
) -> None:
    stranger = photos.scene.kit.people.register("otra@ejemplo.pe")
    with pytest.raises(AlbumNotFoundError):
        sources.role(photos.album, stranger)


def test_fotos_con_su_texto_y_textos_sueltos(
    photos: Photos, sources: MemorySources
) -> None:
    kit = photos.scene.kit
    with_text = photos.upload()
    without = photos.upload()
    SetPhotoDescription(
        kit.albums, kit.photos, kit.descriptions, kit.unit_of_work, kit.clock
    ).execute(photos.owner, photos.album, with_text.photo.id, "Al amanecer.")
    loose = WriteDescription(
        kit.albums, kit.descriptions, kit.unit_of_work, kit.clock
    ).execute(photos.owner, photos.album, "Fue el mejor viaje.")
    of_photo = kit.descriptions.of_photo(photos.album, with_text.photo.id)
    assert of_photo is not None

    found = sources.sources(
        photos.album,
        [with_text.photo.id, without.photo.id],
        [loose.description.id, of_photo.id],
    )

    assert found.photos[with_text.photo.id].description_text == "Al amanecer."
    assert found.photos[without.photo.id].description_id is None
    # El texto de una foto no es un texto suelto: no vuelve como tal.
    assert list(found.texts) == [loose.description.id]


def test_sin_ids_no_consulta_nada(photos: Photos, sources: MemorySources) -> None:
    found = sources.sources(photos.album, [], [])
    assert found.photos == {}
    assert found.texts == {}


def test_el_original_de_una_foto(photos: Photos, sources: MemorySources) -> None:
    uploaded = photos.upload()
    photo = photos.scene.kit.photos.find(photos.album, uploaded.photo.id)
    assert photo is not None

    assert (
        sources.photo_file(photo.file_key)
        == photos.scene.kit.storage.get(photo.file_key).data
    )
