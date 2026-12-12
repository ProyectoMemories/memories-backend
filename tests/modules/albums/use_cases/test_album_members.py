"""Interactores de A3b con dobles: ver, cambiar el rol, sacar y salir.

HU-13 a HU-16; RN-27, RN-69, RN-70, RN-78; D93, D96 (P8).
"""

import uuid

import pytest

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    AlbumNotFoundError,
    AlbumPermissionDeniedError,
    MemberNotFoundError,
    OwnerCannotLeaveError,
    OwnerRoleFixedError,
)
from tests.modules.albums.use_cases.conftest import Scene


def _names(scene: Scene, user: uuid.UUID) -> list[tuple[str, AlbumRole]]:
    members = scene.kit.list_members().execute(user, scene.album)
    return [(m.first_name, m.role) for m in members]


def test_lista_al_dueno_primero_y_luego_por_nombre(scene: Scene) -> None:
    zoe = scene.join("zoe@ejemplo.pe", AlbumRole.EDITOR, "zoe")
    scene.join("ana@ejemplo.pe", AlbumRole.VIEWER, "Ana")

    expected = [
        ("Victor", AlbumRole.OWNER),
        ("Ana", AlbumRole.VIEWER),
        ("zoe", AlbumRole.EDITOR),
    ]
    assert _names(scene, scene.owner) == expected
    # RN-78: cualquier miembro ve la misma lista.
    assert _names(scene, zoe) == expected


def test_la_lista_de_un_album_ajeno_da_404(scene: Scene) -> None:
    stranger = scene.kit.people.register("x@ejemplo.pe")
    with pytest.raises(AlbumNotFoundError):
        scene.kit.list_members().execute(stranger, scene.album)


def test_el_dueno_cambia_el_rol(scene: Scene) -> None:
    ana = scene.join("ana@ejemplo.pe", AlbumRole.EDITOR)
    commits = scene.kit.unit_of_work.commits

    member = scene.kit.change_member_role().execute(
        scene.owner, scene.album, ana, AlbumRole.VIEWER
    )

    assert (member.user_id, member.role) == (ana, AlbumRole.VIEWER)
    assert scene.kit.albums.members[(scene.album, ana)] is AlbumRole.VIEWER
    assert scene.kit.albums.locked[-1] == scene.album
    assert scene.kit.unit_of_work.commits == commits + 1


def test_el_mismo_rol_no_cambia_nada(scene: Scene) -> None:
    ana = scene.join("ana@ejemplo.pe", AlbumRole.EDITOR)
    commits = scene.kit.unit_of_work.commits

    member = scene.kit.change_member_role().execute(
        scene.owner, scene.album, ana, AlbumRole.EDITOR
    )

    assert member.role is AlbumRole.EDITOR
    assert scene.kit.unit_of_work.commits == commits


@pytest.mark.parametrize("role", [AlbumRole.EDITOR, AlbumRole.OWNER])
def test_el_rol_del_dueno_no_cambia_ni_hay_otro_dueno(
    scene: Scene, role: AlbumRole
) -> None:
    ana = scene.join("ana@ejemplo.pe", AlbumRole.EDITOR)
    target = scene.owner if role is AlbumRole.EDITOR else ana
    with pytest.raises(OwnerRoleFixedError):
        scene.kit.change_member_role().execute(scene.owner, scene.album, target, role)


def test_cambiar_el_rol_de_quien_no_es_miembro_da_404(scene: Scene) -> None:
    stranger = scene.kit.people.register("x@ejemplo.pe")
    with pytest.raises(MemberNotFoundError):
        scene.kit.change_member_role().execute(
            scene.owner, scene.album, stranger, AlbumRole.VIEWER
        )


@pytest.mark.parametrize("role", [AlbumRole.EDITOR, AlbumRole.VIEWER])
def test_un_miembro_no_cambia_roles_ni_saca(scene: Scene, role: AlbumRole) -> None:
    me = scene.join("yo@ejemplo.pe", role, "Yo")
    ana = scene.join("ana@ejemplo.pe", AlbumRole.EDITOR)
    with pytest.raises(AlbumPermissionDeniedError):
        scene.kit.change_member_role().execute(me, scene.album, ana, AlbumRole.VIEWER)
    with pytest.raises(AlbumPermissionDeniedError):
        scene.kit.remove_member().execute(me, scene.album, ana)


def test_el_dueno_saca_a_un_miembro_y_pierde_el_acceso(scene: Scene) -> None:
    ana = scene.join("ana@ejemplo.pe", AlbumRole.EDITOR)

    scene.kit.remove_member().execute(scene.owner, scene.album, ana)

    with pytest.raises(AlbumNotFoundError):
        scene.kit.list_members().execute(ana, scene.album)
    # Sacar a quien ya no está da lo mismo (204).
    scene.kit.remove_member().execute(scene.owner, scene.album, ana)
    assert scene.kit.emails.sent == []  # P8 solo avisa al salir


def test_el_dueno_no_se_saca(scene: Scene) -> None:
    with pytest.raises(OwnerCannotLeaveError):
        scene.kit.remove_member().execute(scene.owner, scene.album, scene.owner)


def test_salir_quita_el_acceso_y_avisa_al_dueno(scene: Scene) -> None:
    ana = scene.join("ana@ejemplo.pe", AlbumRole.VIEWER)
    commits = scene.kit.unit_of_work.commits

    scene.kit.leave_album().execute(ana, scene.album)

    assert (scene.album, ana) not in scene.kit.albums.members
    assert scene.kit.albums.locked[-1] == scene.album
    assert scene.kit.unit_of_work.commits == commits + 1
    [email] = scene.kit.emails.sent
    assert email.to == "victor@ejemplo.pe"
    assert email.subject == "Ana Pérez salió de tu álbum"
    assert '"Viaje a Cusco"' in email.text
    # Ya no es miembro: salir otra vez da 404.
    with pytest.raises(AlbumNotFoundError):
        scene.kit.leave_album().execute(ana, scene.album)


def test_el_dueno_no_sale(scene: Scene) -> None:
    with pytest.raises(OwnerCannotLeaveError):
        scene.kit.leave_album().execute(scene.owner, scene.album)
