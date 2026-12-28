"""Reglas de las descripciones (RN-36, RN-54, RN-90)."""

import uuid
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.description import (
    MAX_DESCRIPTION_LENGTH,
    Description,
    can_write_descriptions,
    description_text,
)
from app.modules.albums.entities.errors import InvalidDescriptionError

NOW = datetime(2026, 12, 27, 12, tzinfo=UTC)
ALBUM = uuid.uuid4()
ANA = uuid.uuid4()
LUIS = uuid.uuid4()


def _written(by: uuid.UUID | None = ANA) -> Description:
    written = Description.write(album_id=ALBUM, written_by=ANA, text="Hola", now=NOW)
    return replace(written, written_by=by)


def test_quita_los_espacios_de_los_bordes() -> None:
    assert description_text("  Un día de playa \n") == "Un día de playa"


@pytest.mark.parametrize("raw", ["", "   ", "\n\t", "a" * (MAX_DESCRIPTION_LENGTH + 1)])
def test_rechaza_vacio_o_largo(raw: str) -> None:
    with pytest.raises(InvalidDescriptionError):
        description_text(raw)


def test_acepta_2000_caracteres_con_espacios_alrededor() -> None:
    text = "á" * MAX_DESCRIPTION_LENGTH
    assert description_text(f"  {text}  ") == text


def test_escribir_un_texto_suelto() -> None:
    written = Description.write(album_id=ALBUM, written_by=ANA, text=" Hola ", now=NOW)
    assert (written.photo_id, written.written_by, written.text) == (None, ANA, "Hola")
    assert written.created_at == written.updated_at == NOW


def test_escribir_el_texto_de_una_foto() -> None:
    photo = uuid.uuid4()
    written = Description.write(
        album_id=ALBUM, written_by=ANA, text="Hola", now=NOW, photo_id=photo
    )
    assert written.photo_id == photo


def test_corregir_revisa_el_largo() -> None:
    assert _written().corrected(" Chau ").text == "Chau"
    with pytest.raises(InvalidDescriptionError):
        _written().corrected(" ")


@pytest.mark.parametrize(
    ("role", "allowed"),
    [(AlbumRole.OWNER, True), (AlbumRole.EDITOR, True), (AlbumRole.VIEWER, False)],
)
def test_escriben_el_dueno_y_los_editores(role: AlbumRole, allowed: bool) -> None:
    assert can_write_descriptions(role) is allowed


@pytest.mark.parametrize(
    ("user", "role", "allowed"),
    [
        (ANA, AlbumRole.EDITOR, True),
        (ANA, AlbumRole.OWNER, True),
        (ANA, AlbumRole.VIEWER, False),  # ya no escribe en el álbum
        (LUIS, AlbumRole.OWNER, False),  # el dueño no cambia lo ajeno (RN-90)
        (LUIS, AlbumRole.EDITOR, False),
    ],
)
def test_solo_su_autor_lo_corrige(
    user: uuid.UUID, role: AlbumRole, allowed: bool
) -> None:
    assert _written().can_be_changed_by(user, role) is allowed


@pytest.mark.parametrize(
    ("user", "role", "allowed"),
    [
        (ANA, AlbumRole.EDITOR, True),
        (LUIS, AlbumRole.OWNER, True),
        (LUIS, AlbumRole.EDITOR, False),
        (ANA, AlbumRole.VIEWER, False),
    ],
)
def test_lo_borran_su_autor_o_el_dueno(
    user: uuid.UUID, role: AlbumRole, allowed: bool
) -> None:
    assert _written().can_be_deleted_by(user, role) is allowed


def test_sin_autor_solo_el_dueno_lo_borra_y_nadie_lo_corrige() -> None:
    orphan = _written(by=None)
    assert orphan.can_be_deleted_by(LUIS, AlbumRole.OWNER)
    assert not orphan.can_be_deleted_by(ANA, AlbumRole.EDITOR)
    assert not orphan.can_be_changed_by(LUIS, AlbumRole.OWNER)
