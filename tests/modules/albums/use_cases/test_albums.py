"""Interactores de A1 con dobles (HU-01 a HU-05; RN-05, RN-21, D60, D93)."""

import uuid
from datetime import date

import pytest

from app.modules.albums.entities.album import (
    AlbumDates,
    AlbumRole,
    BaseCategory,
    Category,
)
from app.modules.albums.entities.errors import (
    AlbumNameTakenError,
    AlbumNotFoundError,
    AlbumPermissionDeniedError,
    InvalidAlbumError,
)
from app.modules.albums.use_cases.create_album import NewAlbum
from app.modules.albums.use_cases.ports import AlbumAccess
from app.modules.albums.use_cases.update_album import AlbumChanges
from tests.modules.albums.use_cases.conftest import NOW, AlbumsKit

ANA = uuid.uuid4()
LUIS = uuid.uuid4()
TRAVEL = Category.of_base(BaseCategory.TRAVEL)


def _create(kit: AlbumsKit, owner: uuid.UUID = ANA, name: str = "Cusco") -> AlbumAccess:
    return kit.create_album().execute(owner, NewAlbum(name, TRAVEL, None, AlbumDates()))


# ─── CreateAlbum ──────────────────────────────────────────────────────────


def test_crea_el_album_y_soy_su_duena(kit: AlbumsKit) -> None:
    access = _create(kit)

    assert access.role is AlbumRole.OWNER
    assert access.album.owner_id == ANA
    assert access.album.created_at == NOW
    assert kit.albums.albums[access.album.id] == access.album
    assert kit.unit_of_work.commits == 1


def test_nombre_repetido_con_otras_mayusculas(kit: AlbumsKit) -> None:  # RN-21
    _create(kit, name="Cusco")

    with pytest.raises(AlbumNameTakenError):
        _create(kit, name="  cUSCO ")
    assert kit.unit_of_work.commits == 1


def test_otra_cuenta_puede_usar_el_mismo_nombre(kit: AlbumsKit) -> None:
    _create(kit, owner=ANA)

    assert _create(kit, owner=LUIS).album.owner_id == LUIS


# ─── ListMyAlbums ─────────────────────────────────────────────────────────


def test_lista_por_paginas_del_mas_nuevo_sin_repetir(kit: AlbumsKit) -> None:
    created = [_create(kit, name=f"Álbum {n}").album.id for n in range(5)]

    first = kit.list_my_albums().execute(ANA, limit=2)
    second = kit.list_my_albums().execute(ANA, limit=2, cursor=first.next_cursor)
    last = kit.list_my_albums().execute(ANA, limit=2, cursor=second.next_cursor)

    seen = [a.album.id for page in (first, second, last) for a in page.items]
    assert seen == sorted(created, reverse=True)
    assert last.next_cursor is None


def test_la_lista_no_trae_albumes_ajenos(kit: AlbumsKit) -> None:  # RNF-02
    _create(kit, owner=LUIS)

    assert kit.list_my_albums().execute(ANA).items == []


def test_la_lista_incluye_donde_soy_miembro_con_mi_rol(kit: AlbumsKit) -> None:
    shared = _create(kit, owner=LUIS).album
    kit.albums.members[(shared.id, ANA)] = AlbumRole.VIEWER

    [access] = kit.list_my_albums().execute(ANA).items

    assert access.role is AlbumRole.VIEWER


# ─── GetAlbum ─────────────────────────────────────────────────────────────


def test_ver_mi_album(kit: AlbumsKit) -> None:
    album = _create(kit).album

    assert kit.get_album().execute(ANA, album.id).album == album


def test_un_album_ajeno_o_que_no_existe_da_404(kit: AlbumsKit) -> None:  # D60
    album = _create(kit, owner=LUIS).album

    with pytest.raises(AlbumNotFoundError):
        kit.get_album().execute(ANA, album.id)
    with pytest.raises(AlbumNotFoundError):
        kit.get_album().execute(ANA, uuid.uuid4())


# ─── UpdateAlbum ──────────────────────────────────────────────────────────


def test_edita_solo_lo_que_llega(kit: AlbumsKit) -> None:
    album = _create(kit).album

    access = kit.update_album().execute(
        ANA, album.id, AlbumChanges(description="Con la promo")
    )

    assert access.album.description == "Con la promo"
    assert access.album.name == "Cusco"
    assert access.album.updated_at > album.updated_at
    assert kit.albums.locked == [album.id]
    assert kit.unit_of_work.commits == 2


def test_sin_cambios_no_guarda(kit: AlbumsKit) -> None:
    album = _create(kit).album

    kit.update_album().execute(ANA, album.id, AlbumChanges(name=" Cusco "))

    assert kit.unit_of_work.commits == 1


def test_cambia_a_una_categoria_propia_y_borra_la_descripcion(kit: AlbumsKit) -> None:
    album = _create(kit).album
    kit.update_album().execute(ANA, album.id, AlbumChanges(description="x"))

    access = kit.update_album().execute(
        ANA,
        album.id,
        AlbumChanges(category=Category.of_custom("Promo"), description=None),
    )

    assert access.album.category == Category(custom="Promo")
    assert access.album.description is None


def test_fechas_se_revisan_juntas(kit: AlbumsKit) -> None:  # RN-25
    album = _create(kit).album
    kit.update_album().execute(
        ANA,
        album.id,
        AlbumChanges(date_start=date(2026, 7, 20), date_end=date(2026, 7, 27)),
    )

    # Mover el inicio después del fin que ya está guardado no vale.
    with pytest.raises(InvalidAlbumError) as error:
        kit.update_album().execute(
            ANA, album.id, AlbumChanges(date_start=date(2026, 8, 1))
        )
    assert error.value.code == "invalid_album_dates"

    # Borrar las dos deja el álbum sin fecha.
    access = kit.update_album().execute(
        ANA, album.id, AlbumChanges(date_start=None, date_end=None)
    )
    assert access.album.dates == AlbumDates()


def test_renombrar_a_un_nombre_que_ya_uso(kit: AlbumsKit) -> None:  # RN-21
    _create(kit, name="Lima")
    album = _create(kit, name="Cusco").album

    with pytest.raises(AlbumNameTakenError):
        kit.update_album().execute(ANA, album.id, AlbumChanges(name="lima"))


def test_cambiar_solo_las_mayusculas_del_nombre(kit: AlbumsKit) -> None:
    album = _create(kit, name="cusco").album

    access = kit.update_album().execute(ANA, album.id, AlbumChanges(name="Cusco"))

    assert access.album.name == "Cusco"


@pytest.mark.parametrize("role", [AlbumRole.EDITOR, AlbumRole.VIEWER])
def test_un_miembro_no_edita_ni_borra(kit: AlbumsKit, role: AlbumRole) -> None:
    album = _create(kit, owner=LUIS).album
    kit.albums.members[(album.id, ANA)] = role

    with pytest.raises(AlbumPermissionDeniedError):  # D93
        kit.update_album().execute(ANA, album.id, AlbumChanges(name="Mío"))
    with pytest.raises(AlbumPermissionDeniedError):
        kit.delete_album().execute(ANA, album.id)
    assert album.id in kit.albums.albums


def test_sin_acceso_editar_o_borrar_da_404(kit: AlbumsKit) -> None:  # D60
    album = _create(kit, owner=LUIS).album

    with pytest.raises(AlbumNotFoundError):
        kit.update_album().execute(ANA, album.id, AlbumChanges(name="Mío"))
    with pytest.raises(AlbumNotFoundError):
        kit.delete_album().execute(ANA, album.id)


# ─── DeleteAlbum ──────────────────────────────────────────────────────────


def test_borra_mi_album(kit: AlbumsKit) -> None:  # RN-26
    album = _create(kit).album

    kit.delete_album().execute(ANA, album.id)

    assert album.id not in kit.albums.albums
    assert kit.unit_of_work.commits == 2
