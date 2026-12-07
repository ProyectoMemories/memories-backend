import json
from datetime import date

import pytest

from app.modules.auth.adapters.controllers.superusers_file import (
    SuperusersFileError,
    parse_superusers,
)

VALID = {
    "email": "vic@correo.com",
    "username": "vic.admin",
    "password": "secreto-que-no-sale",
    "first_name": "Victor",
    "paternal_surname": "Vergara",
    "maternal_surname": None,
    "birth_date": "2000-01-31",
}


def test_lee_las_entradas_validas() -> None:
    entries, errors = parse_superusers(json.dumps([VALID]))

    assert errors == []
    [entry] = entries
    assert entry.username == "vic.admin"
    assert entry.birth_date == date(2000, 1, 31)


def test_una_entrada_invalida_dice_cual_y_por_que_sin_lo_escrito() -> None:
    bad = {**VALID, "username": "vic..admin", "birth_date": "AAAA-MM-DD"}

    entries, errors = parse_superusers(json.dumps([bad, {**VALID, "email": "o@c.pe"}]))

    assert len(entries) == 1
    [(label, reason)] = errors
    assert label == "entrada 1 (vic..admin)"
    assert "username" in reason and "birth_date" in reason
    assert "secreto-que-no-sale" not in reason
    assert "AAAA-MM-DD" not in reason


def test_un_campo_de_mas_como_is_superuser_es_un_error() -> None:
    _, errors = parse_superusers(json.dumps([{**VALID, "is_superuser": True}]))

    assert "is_superuser" in errors[0][1]


@pytest.mark.parametrize("text", ["{", '{"email": "x"}'])
def test_un_archivo_roto_o_que_no_es_lista_no_se_usa(text: str) -> None:
    with pytest.raises(SuperusersFileError):
        parse_superusers(text)


def test_un_usuario_raro_no_se_copia_al_log() -> None:
    raro = {**VALID, "username": "mi clave secreta"}

    _, errors = parse_superusers(json.dumps([raro]))

    assert errors[0][0] == "entrada 1"
