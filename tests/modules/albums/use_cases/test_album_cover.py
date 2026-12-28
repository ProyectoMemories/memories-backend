"""Portada del álbum y archivos al borrar el álbum (A4a, HU-20, HU-21, D97)."""

import uuid

import pytest

from app.modules.albums.entities.album import AlbumCover
from app.modules.albums.entities.errors import (
    AlbumPermissionDeniedError,
    CoverNotFoundError,
    PhotoNotFoundError,
    UnsupportedPhotoTypeError,
)
from app.modules.albums.use_cases.album_cover import (
    CoverChanger,
    GetCover,
    RemoveCover,
    SetCoverPhoto,
    UploadCover,
)
from tests.modules.albums.use_cases.photo_fakes import (
    CLEANED,
    JPEG,
    NOT_AN_IMAGE,
    PNG,
)
from tests.modules.albums.use_cases.photo_scene import Photos


class Covers:
    def __init__(self, photos: Photos) -> None:
        kit = photos.scene.kit
        self.photos = photos
        changer = CoverChanger(
            kit.albums,
            kit.tags,
            kit.descriptions,
            kit.storage,
            kit.unit_of_work,
            kit.memories,
        )
        inspector = photos.upload_case._inspector  # noqa: SLF001: el mismo doble
        self.set_photo = SetCoverPhoto(kit.albums, kit.photos, changer)
        self.upload = UploadCover(kit.albums, kit.storage, inspector, changer)
        self.remove = RemoveCover(kit.albums, changer)
        self.get = GetCover(kit.albums, kit.photos, kit.storage)

    def cover(self) -> AlbumCover | None:
        return self.photos.scene.kit.albums.albums[self.photos.album].cover


@pytest.fixture
def covers(photos: Photos) -> Covers:
    return Covers(photos)


def test_el_dueno_elige_una_foto_y_todos_la_ven(covers: Covers) -> None:
    p = covers.photos
    photo = p.upload(p.editor).photo

    detail = covers.set_photo.execute(p.owner, p.album, photo.id)

    assert detail.album.cover == AlbumCover(photo_id=photo.id)
    assert covers.get.execute(p.viewer, p.album).data == JPEG + CLEANED


def test_sube_una_imagen_que_no_queda_entre_las_fotos(covers: Covers) -> None:
    p = covers.photos

    detail = covers.upload.execute(p.owner, p.album, PNG)

    cover = detail.album.cover
    assert cover is not None and cover.upload_key is not None
    shown = covers.get.execute(p.editor, p.album)
    assert (shown.data, shown.content_type) == (PNG + CLEANED, "image/png")  # RN-86
    assert p.gateway.photos == {}


def test_si_falla_despues_de_confirmar_la_portada_subida_no_se_borra(
    covers: Covers, monkeypatch: pytest.MonkeyPatch
) -> None:
    p = covers.photos

    def tags_down(album_id: uuid.UUID) -> list[object]:
        raise RuntimeError("la base se cayó al leer las etiquetas")

    monkeypatch.setattr(p.scene.kit.tags, "tags_of", tags_down)

    with pytest.raises(RuntimeError):
        covers.upload.execute(p.owner, p.album, PNG)

    cover = covers.cover()
    assert cover is not None and cover.upload_key is not None
    assert cover.upload_key in p.storage.files  # D97: en uso, no se borra


def test_si_la_base_falla_antes_de_confirmar_la_imagen_nueva_se_borra(
    covers: Covers, monkeypatch: pytest.MonkeyPatch
) -> None:
    p = covers.photos

    def commit_down() -> None:
        raise RuntimeError("la base se cayó")

    monkeypatch.setattr(p.scene.kit.unit_of_work, "commit", commit_down)

    with pytest.raises(RuntimeError):
        covers.upload.execute(p.owner, p.album, PNG)

    assert p.storage.files == {}


def test_cambiar_la_portada_borra_la_imagen_subida_anterior(covers: Covers) -> None:
    p = covers.photos
    first = covers.upload.execute(p.owner, p.album, PNG).album.cover
    assert first is not None and first.upload_key is not None

    covers.upload.execute(p.owner, p.album, JPEG)

    assert first.upload_key not in p.storage.files


def test_elegir_una_foto_no_borra_ninguna_foto(covers: Covers) -> None:
    p = covers.photos
    photo = p.upload().photo
    covers.set_photo.execute(p.owner, p.album, photo.id)

    covers.remove.execute(p.owner, p.album)

    assert covers.cover() is None
    assert photo.file_key in p.storage.files


def test_quitar_la_portada_subida_la_borra(covers: Covers) -> None:
    p = covers.photos
    covers.upload.execute(p.owner, p.album, PNG)

    covers.remove.execute(p.owner, p.album)

    assert covers.cover() is None
    assert p.storage.files == {}
    with pytest.raises(CoverNotFoundError):
        covers.get.execute(p.owner, p.album)


def test_solo_el_dueno_cambia_la_portada(covers: Covers) -> None:
    p = covers.photos
    photo = p.upload(p.editor).photo
    with pytest.raises(AlbumPermissionDeniedError):
        covers.set_photo.execute(p.editor, p.album, photo.id)
    with pytest.raises(AlbumPermissionDeniedError):
        covers.upload.execute(p.editor, p.album, PNG)
    with pytest.raises(AlbumPermissionDeniedError):
        covers.remove.execute(p.viewer, p.album)
    assert p.storage.files.keys() == set(photo.keys)


def test_una_foto_de_otro_album_no_sirve_de_portada(covers: Covers) -> None:
    p = covers.photos
    with pytest.raises(PhotoNotFoundError):
        covers.set_photo.execute(p.owner, p.album, uuid.uuid4())


def test_una_imagen_que_no_es_foto_no_se_sube(covers: Covers) -> None:
    p = covers.photos
    with pytest.raises(UnsupportedPhotoTypeError):
        covers.upload.execute(p.owner, p.album, NOT_AN_IMAGE)
    assert p.storage.files == {}


def test_borrar_la_foto_de_portada_deja_el_album_sin_portada(covers: Covers) -> None:
    # En la base lo hace fk_album_cover_photo (SET NULL); aquí, el doble.
    p = covers.photos
    photo = p.upload().photo
    covers.set_photo.execute(p.owner, p.album, photo.id)
    p.scene.kit.albums.set_cover(p.album, None)  # lo que hace la base
    p.delete_case.execute(p.owner, p.album, photo.id)
    with pytest.raises(CoverNotFoundError):
        covers.get.execute(p.owner, p.album)


def test_borrar_el_album_borra_sus_fotos_y_su_portada(covers: Covers) -> None:
    p = covers.photos
    p.upload()
    p.upload(p.editor)
    covers.upload.execute(p.owner, p.album, PNG)
    assert len(p.storage.files) == 5

    p.scene.kit.delete_album().execute(p.owner, p.album)

    assert p.storage.files == {}


def test_si_s3_falla_el_album_igual_se_borra(covers: Covers) -> None:
    p = covers.photos
    p.upload()
    p.storage.failing = True

    p.scene.kit.delete_album().execute(p.owner, p.album)

    assert p.album not in p.scene.kit.albums.albums
