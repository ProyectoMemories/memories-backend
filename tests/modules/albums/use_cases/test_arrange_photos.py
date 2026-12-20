"""El orden de las fotos del álbum (A4e, HU-30 a HU-33, RN-87, RN-88)."""

import uuid

import pytest

from app.modules.albums.entities.album import AlbumRole, PhotoOrder
from app.modules.albums.entities.errors import (
    AlbumNotFoundError,
    AlbumPermissionDeniedError,
    InvalidPhotoOrderError,
    PhotoOrderChangedError,
    PhotoOrderOutdatedError,
)
from app.modules.albums.entities.photo import PHOTOS_PAGE_SIZE
from app.modules.albums.use_cases.update_album import AlbumChanges
from tests.modules.albums.use_cases.photo_scene import Photos


def _set_order(photos: Photos, order: PhotoOrder) -> None:
    photos.scene.kit.update_album().execute(
        photos.owner, photos.album, AlbumChanges(photo_order=order)
    )


def _order(photos: Photos) -> PhotoOrder:
    return photos.scene.kit.albums.albums[photos.album].photo_order


def _listed(photos: Photos) -> list[uuid.UUID]:
    page = photos.list_case.execute(photos.viewer, photos.album, None)
    return [view.photo.id for view in page.items]


def _three(photos: Photos) -> list[uuid.UUID]:
    return [photos.upload(month=month).photo.id for month in (1, 2, 3)]


def test_el_dueno_ordena_y_el_album_pasa_a_personalizado(photos: Photos) -> None:
    a, b, c = _three(photos)

    photos.arrange_case.execute(photos.owner, photos.album, [b, c, a])

    assert _order(photos) is PhotoOrder.CUSTOM
    assert _listed(photos) == [b, c, a]
    assert photos.album in photos.scene.kit.albums.locked


def test_el_editor_ordena_solo_si_ya_es_personalizado(photos: Photos) -> None:
    a, b, c = _three(photos)
    with pytest.raises(AlbumPermissionDeniedError):
        photos.arrange_case.execute(photos.editor, photos.album, [c, a, b])
    _set_order(photos, PhotoOrder.CUSTOM)

    photos.arrange_case.execute(photos.editor, photos.album, [c, a, b])

    assert _listed(photos) == [c, a, b]


def test_el_lector_no_ordena_y_un_ajeno_recibe_404(photos: Photos) -> None:
    ids = _three(photos)
    _set_order(photos, PhotoOrder.CUSTOM)
    stranger = photos.scene.kit.people.register("x@ejemplo.pe")

    with pytest.raises(AlbumPermissionDeniedError):
        photos.arrange_case.execute(photos.viewer, photos.album, ids[::-1])
    with pytest.raises(AlbumNotFoundError):
        photos.arrange_case.execute(stranger, photos.album, ids[::-1])
    assert _listed(photos) == ids


def test_si_las_fotos_cambiaron_no_guarda_nada(photos: Photos) -> None:
    a, b, c = _three(photos)

    for wanted in ([a, b], [a, b, c, uuid.uuid4()]):
        with pytest.raises(PhotoOrderOutdatedError):
            photos.arrange_case.execute(photos.owner, photos.album, wanted)
    with pytest.raises(InvalidPhotoOrderError):
        photos.arrange_case.execute(photos.owner, photos.album, [a, b, c, a])

    assert _order(photos) is PhotoOrder.TAKEN_DESC
    assert [photos.gateway.positions[i] for i in (a, b, c)] == [1, 2, 3]


def test_una_foto_nueva_va_al_final_con_el_album_bloqueado(photos: Photos) -> None:
    a, b, c = _three(photos)
    photos.arrange_case.execute(photos.owner, photos.album, [c, b, a])
    locked = photos.scene.kit.albums.locked
    locked.clear()
    photos.delete_case.execute(photos.owner, photos.album, b)
    assert locked == [photos.album]  # sin esto, borrar y ordenar se traban
    locked.clear()

    new = photos.upload(photos.editor, month=12, year=2020).photo.id

    assert locked == [photos.album]
    assert _listed(photos) == [c, a, new]


def test_si_pierde_el_permiso_mientras_sube_no_queda_nada(
    photos: Photos, monkeypatch: pytest.MonkeyPatch
) -> None:
    # El permiso se revisa otra vez con el álbum bloqueado, antes de la fila.
    real_put = photos.storage.put

    def put(key: str, data: bytes, content_type: str) -> None:
        real_put(key, data, content_type)
        members = photos.scene.kit.albums.members
        members[(photos.album, photos.editor)] = AlbumRole.VIEWER

    monkeypatch.setattr(photos.storage, "put", put)

    with pytest.raises(AlbumPermissionDeniedError):
        photos.upload(photos.editor)
    assert photos.storage.files == {}
    assert photos.gateway.photos == {}


def test_un_cursor_de_otro_orden_se_rechaza(photos: Photos) -> None:
    for _ in range(PHOTOS_PAGE_SIZE + 1):
        photos.upload()
    first = photos.list_case.execute(photos.viewer, photos.album, None)
    _set_order(photos, PhotoOrder.CUSTOM)

    with pytest.raises(PhotoOrderChangedError):
        photos.list_case.execute(photos.viewer, photos.album, first.next_cursor)


def test_solo_el_dueno_cambia_el_modo(photos: Photos) -> None:
    changes = AlbumChanges(photo_order=PhotoOrder.TAKEN_ASC)
    for user in (photos.editor, photos.viewer):
        with pytest.raises(AlbumPermissionDeniedError):
            photos.scene.kit.update_album().execute(user, photos.album, changes)

    _set_order(photos, PhotoOrder.TAKEN_ASC)

    assert _order(photos) is PhotoOrder.TAKEN_ASC
