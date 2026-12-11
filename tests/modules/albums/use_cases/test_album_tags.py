"""Interactores de A2 con dobles (HU-06 a HU-08; RN-05, RN-72, D60, D93)."""

import uuid

import pytest

from app.modules.albums.entities.album import (
    AlbumDates,
    AlbumRole,
    BaseCategory,
    Category,
)
from app.modules.albums.entities.errors import (
    AlbumNotFoundError,
    AlbumPermissionDeniedError,
)
from app.modules.albums.entities.tag import TagName
from app.modules.albums.use_cases.create_album import NewAlbum
from app.modules.albums.use_cases.ports import VisibleTag
from app.modules.albums.use_cases.update_album import AlbumChanges
from tests.modules.albums.use_cases.conftest import AlbumsKit

ANA = uuid.uuid4()
LUIS = uuid.uuid4()
CUSCO = TagName.parse("cusco")
PROMO = TagName.parse("promo")


def _album(kit: AlbumsKit, owner: uuid.UUID = ANA) -> uuid.UUID:
    travel = Category.of_base(BaseCategory.TRAVEL)
    new = NewAlbum("Cusco", travel, None, AlbumDates())
    return kit.create_album().execute(owner, new).album.id


def _member(kit: AlbumsKit, album_id: uuid.UUID, role: AlbumRole) -> None:
    kit.albums.members[(album_id, LUIS)] = role


# ─── AddAlbumTag ──────────────────────────────────────────────────────────


def test_pone_etiquetas_y_devuelve_la_lista_en_orden(kit: AlbumsKit) -> None:
    album_id = _album(kit)
    commits = kit.unit_of_work.commits

    kit.add_album_tag().execute(ANA, album_id, PROMO)
    tags = kit.add_album_tag().execute(ANA, album_id, CUSCO)

    assert tags == (VisibleTag("cusco", True), VisibleTag("promo", True))
    assert kit.albums.locked.count(album_id) == 2
    assert kit.unit_of_work.commits == commits + 2


def test_repetir_una_etiqueta_no_la_duplica(kit: AlbumsKit) -> None:
    album_id = _album(kit)
    kit.add_album_tag().execute(ANA, album_id, CUSCO)

    tags = kit.add_album_tag().execute(ANA, album_id, TagName.parse("#CUSCO"))

    assert tags == (VisibleTag("cusco", True),)


def test_el_editor_pone_etiquetas_y_el_lector_no(kit: AlbumsKit) -> None:
    album_id = _album(kit)
    _member(kit, album_id, AlbumRole.EDITOR)
    assert kit.add_album_tag().execute(LUIS, album_id, CUSCO)

    _member(kit, album_id, AlbumRole.VIEWER)
    with pytest.raises(AlbumPermissionDeniedError):
        kit.add_album_tag().execute(LUIS, album_id, PROMO)


def test_en_un_album_ajeno_responde_que_no_existe(kit: AlbumsKit) -> None:
    album_id = _album(kit, owner=LUIS)

    with pytest.raises(AlbumNotFoundError):
        kit.add_album_tag().execute(ANA, album_id, CUSCO)
    with pytest.raises(AlbumNotFoundError):
        kit.remove_album_tag().execute(ANA, album_id, CUSCO)
    assert kit.tags.tags_of(album_id) == []


# ─── RemoveAlbumTag ───────────────────────────────────────────────────────


def test_la_duena_quita_cualquier_etiqueta(kit: AlbumsKit) -> None:
    album_id = _album(kit)
    _member(kit, album_id, AlbumRole.EDITOR)
    kit.add_album_tag().execute(LUIS, album_id, CUSCO)

    kit.remove_album_tag().execute(ANA, album_id, CUSCO)

    assert kit.tags.tags_of(album_id) == []


def test_quitar_una_que_no_esta_no_falla(kit: AlbumsKit) -> None:
    album_id = _album(kit)
    commits = kit.unit_of_work.commits

    kit.remove_album_tag().execute(ANA, album_id, CUSCO)

    assert kit.unit_of_work.commits == commits


def test_el_editor_quita_solo_las_suyas(kit: AlbumsKit) -> None:
    # RN-72
    album_id = _album(kit)
    _member(kit, album_id, AlbumRole.EDITOR)
    kit.add_album_tag().execute(ANA, album_id, CUSCO)
    kit.add_album_tag().execute(LUIS, album_id, PROMO)

    with pytest.raises(AlbumPermissionDeniedError):
        kit.remove_album_tag().execute(LUIS, album_id, CUSCO)
    kit.remove_album_tag().execute(LUIS, album_id, PROMO)

    assert [t.name.value for t in kit.tags.tags_of(album_id)] == ["cusco"]
    # La escritura también filtra por quien la puso, por si cambia entre leer y
    # borrar; el dueño quita sin ese filtro.
    kit.remove_album_tag().execute(ANA, album_id, CUSCO)
    assert kit.tags.removed_with == [LUIS, None]


def test_el_lector_no_quita_ni_una_que_no_esta(kit: AlbumsKit) -> None:
    album_id = _album(kit)
    _member(kit, album_id, AlbumRole.VIEWER)

    with pytest.raises(AlbumPermissionDeniedError):
        kit.remove_album_tag().execute(LUIS, album_id, CUSCO)


# ─── Etiquetas al ver y al editar el álbum (HU-07) ───────────────────────


def test_ver_el_album_trae_sus_etiquetas_y_cuales_puedo_quitar(kit: AlbumsKit) -> None:
    album_id = _album(kit)
    _member(kit, album_id, AlbumRole.EDITOR)
    kit.add_album_tag().execute(ANA, album_id, CUSCO)
    kit.add_album_tag().execute(LUIS, album_id, PROMO)

    as_owner = kit.get_album().execute(ANA, album_id)
    as_editor = kit.get_album().execute(LUIS, album_id)

    assert as_owner.tags == (VisibleTag("cusco", True), VisibleTag("promo", True))
    assert as_editor.tags == (VisibleTag("cusco", False), VisibleTag("promo", True))


def test_editar_el_album_devuelve_sus_etiquetas(kit: AlbumsKit) -> None:
    album_id = _album(kit)
    kit.add_album_tag().execute(ANA, album_id, CUSCO)

    detail = kit.update_album().execute(ANA, album_id, AlbumChanges(name="Perú"))

    assert detail.album.name == "Perú"
    assert detail.tags == (VisibleTag("cusco", True),)
