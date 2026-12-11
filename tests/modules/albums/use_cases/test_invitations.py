"""Interactores de A3 con dobles: invitar, ver y anular (HU-10, HU-11).

Reglas: RN-05, RN-28, RN-76, RN-77, RN-80; D60, D93, D96.
"""

import uuid
from datetime import timedelta

import pytest

from app.modules.albums.entities.album import AlbumDates, AlbumRole, Category
from app.modules.albums.entities.errors import (
    AlbumFullError,
    AlbumNotFoundError,
    AlbumPermissionDeniedError,
    AlreadyMemberError,
    CannotInviteYourselfError,
    InvitationNotFoundError,
)
from app.modules.albums.use_cases.create_album import NewAlbum
from tests.modules.albums.use_cases.conftest import AlbumsKit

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

    def join(self, email: str, role: AlbumRole = AlbumRole.VIEWER) -> uuid.UUID:
        user = self.kit.people.register(email)
        self.kit.albums.members[(self.album, user)] = role
        return user

    def pending(self) -> list[tuple[str, AlbumRole]]:
        found = self.kit.list_invitations().execute(self.owner, self.album)
        return [(i.email, i.role) for i in found]


@pytest.fixture
def scene(kit: AlbumsKit) -> Scene:
    return Scene(kit)


# ─── InviteMember ─────────────────────────────────────────────────────────


def test_el_dueno_invita_y_sale_el_correo_con_el_enlace(scene: Scene) -> None:
    commits = scene.kit.unit_of_work.commits
    scene.invite(" Ana@Ejemplo.PE ", AlbumRole.EDITOR)

    assert scene.pending() == [("ana@ejemplo.pe", AlbumRole.EDITOR)]
    assert scene.kit.unit_of_work.commits == commits + 1
    assert scene.kit.albums.locked[-1] == scene.album  # RN-80 cuenta bloqueado
    [email] = scene.kit.emails.sent
    assert email.to == "ana@ejemplo.pe"
    assert "Victor Pérez te invita" in email.subject
    assert '"Viaje a Cusco" como editor' in email.text
    assert "http://localhost:3000/invitations?token=token-1" in email.text
    # Solo se guarda el hash del token.
    assert list(scene.kit.invitations.hashes) == ["hash:token-1"]


def test_invitar_otra_vez_anula_la_anterior(scene: Scene) -> None:
    # RN-77: una pendiente por correo; sirve para corregir el rol.
    scene.invite("ana@ejemplo.pe", AlbumRole.EDITOR)
    scene.invite("ANA@ejemplo.pe", AlbumRole.VIEWER)

    assert scene.pending() == [("ana@ejemplo.pe", AlbumRole.VIEWER)]
    assert len(scene.kit.emails.sent) == 2


def test_un_correo_que_ya_es_miembro_da_409(scene: Scene) -> None:
    scene.join("ana@ejemplo.pe")
    with pytest.raises(AlreadyMemberError):
        scene.invite("Ana@ejemplo.pe")
    assert scene.kit.emails.sent == []


def test_no_se_invita_a_si_mismo(scene: Scene) -> None:
    with pytest.raises(CannotInviteYourselfError):
        scene.invite("VICTOR@ejemplo.pe")


def test_hasta_10_personas_contando_dueno_miembros_y_pendientes(
    scene: Scene,
) -> None:
    # RN-80: dueño + 6 miembros + 3 pendientes = 10.
    for n in range(6):
        scene.join(f"m{n}@ejemplo.pe")
    for n in range(3):
        scene.invite(f"p{n}@ejemplo.pe")

    with pytest.raises(AlbumFullError):
        scene.invite("nueva@ejemplo.pe")
    # Reinvitar a una pendiente no suma: la reemplaza (RN-77).
    scene.invite("p0@ejemplo.pe", AlbumRole.VIEWER)


def test_una_pendiente_vencida_no_ocupa_lugar(scene: Scene) -> None:
    for n in range(8):
        scene.join(f"m{n}@ejemplo.pe")
    scene.invite("vieja@ejemplo.pe")
    scene.kit.now += timedelta(hours=24)

    scene.invite("nueva@ejemplo.pe")
    assert [email for email, _ in scene.pending()] == ["nueva@ejemplo.pe"]


@pytest.mark.parametrize("role", [AlbumRole.EDITOR, AlbumRole.VIEWER])
def test_un_miembro_no_invita(scene: Scene, role: AlbumRole) -> None:
    member = scene.join("luis@ejemplo.pe", role)
    with pytest.raises(AlbumPermissionDeniedError):
        scene.invite("ana@ejemplo.pe", by=member)
    assert scene.kit.emails.sent == []


def test_otra_cuenta_no_ve_el_album(scene: Scene) -> None:
    stranger = scene.kit.people.register("otro@ejemplo.pe")
    with pytest.raises(AlbumNotFoundError):
        scene.invite("ana@ejemplo.pe", by=stranger)


# ─── ListInvitations y RevokeInvitation ───────────────────────────────────


def test_la_lista_trae_solo_pendientes_de_la_mas_nueva_a_la_mas_antigua(
    scene: Scene,
) -> None:
    scene.invite("a@ejemplo.pe")
    scene.invite("b@ejemplo.pe")
    scene.invite("c@ejemplo.pe")
    [newest, *_] = scene.kit.list_invitations().execute(scene.owner, scene.album)
    scene.kit.revoke_invitation().execute(scene.owner, scene.album, newest.id)

    assert [email for email, _ in scene.pending()] == ["b@ejemplo.pe", "a@ejemplo.pe"]


def test_anular_dos_veces_no_es_error(scene: Scene) -> None:
    scene.invite()
    [invitation] = scene.kit.list_invitations().execute(scene.owner, scene.album)
    revoke = scene.kit.revoke_invitation()
    revoke.execute(scene.owner, scene.album, invitation.id)
    commits = scene.kit.unit_of_work.commits

    revoke.execute(scene.owner, scene.album, invitation.id)
    assert scene.kit.unit_of_work.commits == commits


def test_anular_una_de_otro_album_da_404(scene: Scene) -> None:
    scene.invite()
    [invitation] = scene.kit.list_invitations().execute(scene.owner, scene.album)
    other = Scene(scene.kit)
    with pytest.raises(InvitationNotFoundError):
        scene.kit.revoke_invitation().execute(other.owner, other.album, invitation.id)


@pytest.mark.parametrize("role", [AlbumRole.EDITOR, AlbumRole.VIEWER])
def test_un_miembro_no_ve_las_invitaciones(scene: Scene, role: AlbumRole) -> None:
    # RN-78: las pendientes, con su correo, solo las ve el dueño.
    member = scene.join("luis@ejemplo.pe", role)
    with pytest.raises(AlbumPermissionDeniedError):
        scene.kit.list_invitations().execute(member, scene.album)


def test_otra_cuenta_no_ve_las_invitaciones(scene: Scene) -> None:
    stranger = scene.kit.people.register("otro@ejemplo.pe")
    with pytest.raises(AlbumNotFoundError):
        scene.kit.list_invitations().execute(stranger, scene.album)
