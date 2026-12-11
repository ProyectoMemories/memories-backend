"""Reglas de las invitaciones (RN-28, RN-76, RN-80; D96)."""

import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.errors import (
    AlbumFullError,
    CannotInviteYourselfError,
    InvitationExpiredError,
    InvitationForAnotherAccountError,
    InvitationNotFoundError,
)
from app.modules.albums.entities.invitation import (
    ALBUM_PEOPLE_LIMIT,
    Invitation,
    can_invite,
    check_not_yourself,
    check_room_for_person,
)

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


def _invitation(email: str = "Ana@Ejemplo.pe ") -> Invitation:
    return Invitation.create(uuid.uuid4(), email, AlbumRole.EDITOR, uuid.uuid4(), NOW)


def test_crear_guarda_el_correo_en_minusculas_y_vence_en_24_horas() -> None:
    invitation = _invitation()
    assert invitation.email == "ana@ejemplo.pe"
    assert invitation.expires_at == NOW + timedelta(hours=24)
    assert invitation.is_pending(NOW)


def test_no_se_invita_como_dueno() -> None:
    with pytest.raises(ValueError):
        Invitation.create(uuid.uuid4(), "a@b.pe", AlbumRole.OWNER, uuid.uuid4(), NOW)


def test_a_las_24_horas_ya_esta_vencida() -> None:
    # RN-28: vence en 24 h; justo en ese instante ya no sirve.
    invitation = _invitation()
    later = NOW + timedelta(hours=24)
    assert not invitation.is_pending(later)
    with pytest.raises(InvitationExpiredError):
        invitation.check_can_accept("ana@ejemplo.pe", later)


def test_la_acepta_la_cuenta_de_ese_correo_sin_importar_mayusculas() -> None:
    invitation = _invitation()
    invitation.check_can_accept("ANA@ejemplo.PE", NOW + timedelta(hours=23))


def test_otra_cuenta_no_la_acepta() -> None:
    # RN-76: la invitación es del correo.
    with pytest.raises(InvitationForAnotherAccountError):
        _invitation().check_can_accept("otra@ejemplo.pe", NOW)


def test_aceptada_queda_usada_y_no_sirve_otra_vez() -> None:
    user_id = uuid.uuid4()
    used = _invitation().accept(user_id, NOW)
    assert (used.used_at, used.used_by) == (NOW, user_id)
    assert not used.is_pending(NOW)
    with pytest.raises(InvitationNotFoundError):
        used.check_can_accept("ana@ejemplo.pe", NOW)


def test_usada_o_anulada_dice_no_encontrada_aunque_tambien_haya_vencido() -> None:
    later = NOW + timedelta(days=2)
    revoked = replace(_invitation(), revoked_at=NOW)
    assert not revoked.is_pending(NOW)
    with pytest.raises(InvitationNotFoundError):
        revoked.check_can_accept("otra@ejemplo.pe", later)


def test_solo_el_dueno_invita() -> None:
    assert can_invite(AlbumRole.OWNER)
    assert not can_invite(AlbumRole.EDITOR)
    assert not can_invite(AlbumRole.VIEWER)


def test_no_se_invita_a_si_mismo() -> None:
    with pytest.raises(CannotInviteYourselfError):
        check_not_yourself("victor@ejemplo.pe", " Victor@Ejemplo.PE")
    check_not_yourself("victor@ejemplo.pe", "ana@ejemplo.pe")


def test_hasta_10_personas_por_album() -> None:
    # RN-80: con 9 cabe una más; con 10, no.
    check_room_for_person(ALBUM_PEOPLE_LIMIT - 1)
    with pytest.raises(AlbumFullError):
        check_room_for_person(ALBUM_PEOPLE_LIMIT)
