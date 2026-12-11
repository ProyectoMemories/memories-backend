"""Interactores de A3 con dobles: ver y aceptar una invitación (HU-12).

Reglas: RN-28, RN-76; D96 (P1, P3, P8).
"""

import uuid
from datetime import timedelta

import pytest

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    InvitationExpiredError,
    InvitationForAnotherAccountError,
    InvitationNotFoundError,
)
from tests.modules.albums.use_cases.conftest import Scene

TOKEN = "token-1"  # el primero que entrega FakeTokens


@pytest.fixture
def invited(scene: Scene) -> Scene:
    scene.invite("ana@ejemplo.pe", AlbumRole.EDITOR)
    scene.kit.emails.sent.clear()
    return scene


def _ana(scene: Scene, email: str = "Ana@ejemplo.pe") -> uuid.UUID:
    return scene.kit.people.register(email, "Ana")


def test_ver_muestra_album_quien_invita_y_rol(invited: Scene) -> None:
    preview = invited.kit.preview_invitation().execute("ANA@ejemplo.pe", TOKEN)

    assert preview.album_id == invited.album
    assert preview.album_name == "Viaje a Cusco"
    assert preview.role is AlbumRole.EDITOR
    assert preview.invited_by is not None
    assert preview.invited_by.username == "victor"


def test_ver_sin_la_cuenta_de_quien_invito_trae_none(invited: Scene) -> None:
    invited.kit.people.people.pop(invited.owner)
    preview = invited.kit.preview_invitation().execute("ana@ejemplo.pe", TOKEN)
    assert preview.invited_by is None


def test_aceptar_la_hace_miembro_y_avisa_al_dueno(invited: Scene) -> None:
    ana = _ana(invited)
    commits = invited.kit.unit_of_work.commits

    joined = invited.kit.accept_invitation().execute(ana, "ana@ejemplo.pe", TOKEN)

    assert (joined.album_id, joined.role) == (invited.album, AlbumRole.EDITOR)
    assert invited.kit.albums.members[(invited.album, ana)] is AlbumRole.EDITOR
    assert invited.kit.invitations.locked == ["hash:token-1"]
    assert invited.kit.unit_of_work.commits == commits + 1
    assert invited.pending() == []  # quedó usada
    # D96 (P8): el dueño se entera.
    [email] = invited.kit.emails.sent
    assert email.to == "victor@ejemplo.pe"
    assert "Ana Pérez aceptó tu invitación" in email.subject
    assert '"Viaje a Cusco"' in email.text


def test_no_sirve_dos_veces(invited: Scene) -> None:
    ana = _ana(invited)
    accept = invited.kit.accept_invitation()
    accept.execute(ana, "ana@ejemplo.pe", TOKEN)
    with pytest.raises(InvitationNotFoundError):
        accept.execute(ana, "ana@ejemplo.pe", TOKEN)


def test_si_ya_era_miembro_su_rol_no_cambia_y_no_se_avisa(invited: Scene) -> None:
    ana = invited.join("ana@ejemplo.pe", AlbumRole.VIEWER)

    joined = invited.kit.accept_invitation().execute(ana, "ana@ejemplo.pe", TOKEN)

    assert joined.role is AlbumRole.VIEWER
    assert invited.kit.albums.members[(invited.album, ana)] is AlbumRole.VIEWER
    assert invited.kit.emails.sent == []


def test_el_dueno_que_la_acepta_sigue_siendo_dueno(scene: Scene) -> None:
    # No se puede invitar a sí mismo, pero si su correo coincidiera (un cambio
    # de correo futuro), aceptar no lo vuelve miembro.
    scene.invite("nuevo@ejemplo.pe")
    joined = scene.kit.accept_invitation().execute(
        scene.owner, "nuevo@ejemplo.pe", TOKEN
    )
    assert joined.role is AlbumRole.OWNER
    assert (scene.album, scene.owner) not in scene.kit.albums.members


def test_otra_cuenta_no_la_acepta_y_sigue_pendiente(invited: Scene) -> None:
    # RN-76: un enlace reenviado no sirve.
    luis = invited.kit.people.register("luis@ejemplo.pe")
    with pytest.raises(InvitationForAnotherAccountError):
        invited.kit.accept_invitation().execute(luis, "luis@ejemplo.pe", TOKEN)
    with pytest.raises(InvitationForAnotherAccountError):
        invited.kit.preview_invitation().execute("luis@ejemplo.pe", TOKEN)
    assert invited.pending() == [("ana@ejemplo.pe", AlbumRole.EDITOR)]


def test_vencida_da_su_propio_error(invited: Scene) -> None:
    invited.kit.now += timedelta(hours=24)
    with pytest.raises(InvitationExpiredError):
        invited.kit.preview_invitation().execute("ana@ejemplo.pe", TOKEN)
    with pytest.raises(InvitationExpiredError):
        invited.kit.accept_invitation().execute(_ana(invited), "ana@ejemplo.pe", TOKEN)


@pytest.mark.parametrize("token", ["no-existe", ""])
def test_un_token_que_no_existe_da_404(invited: Scene, token: str) -> None:
    with pytest.raises(InvitationNotFoundError):
        invited.kit.preview_invitation().execute("ana@ejemplo.pe", token)


def test_anulada_da_404_aunque_sea_de_otro_correo(invited: Scene) -> None:
    # En orden: usada o anulada no dice nada más.
    invited.invite("ana@ejemplo.pe", AlbumRole.VIEWER)  # anula token-1
    with pytest.raises(InvitationNotFoundError):
        invited.kit.preview_invitation().execute("luis@ejemplo.pe", TOKEN)
