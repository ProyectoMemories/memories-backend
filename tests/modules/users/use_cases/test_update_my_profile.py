"""UpdateMyProfile con dobles, sin base de datos (HU-02, D83)."""

import uuid

import pytest

from app.modules.users.use_cases.errors import ProfileNotFoundError
from app.modules.users.use_cases.update_my_profile import (
    ProfileChanges,
    UpdateMyProfile,
)
from tests.modules.users.use_cases.fakes import (
    FakeUnitOfWork,
    InMemoryProfileGateway,
    make_profile,
)


def test_cambia_solo_lo_que_llega_y_confirma_una_vez() -> None:
    ana = make_profile("ana.rios", maternal_surname="Paz")
    profiles, unit_of_work = InMemoryProfileGateway(ana), FakeUnitOfWork()

    updated = UpdateMyProfile(profiles, unit_of_work).execute(
        ana.id, ProfileChanges(first_name="Anita")
    )

    assert (updated.first_name, updated.paternal_surname, updated.maternal_surname) == (
        "Anita",
        "Ríos",
        "Paz",
    )
    # El usuario y el correo no se tocan.
    assert (updated.username, updated.email) == (ana.username, ana.email)
    assert profiles.saved == [updated]
    assert unit_of_work.commits == 1


def test_none_quita_el_apellido_materno() -> None:
    ana = make_profile("ana.rios", maternal_surname="Paz")

    updated = UpdateMyProfile(InMemoryProfileGateway(ana), FakeUnitOfWork()).execute(
        ana.id, ProfileChanges(maternal_surname=None)
    )

    assert updated.maternal_surname is None


def test_sin_cambios_no_guarda() -> None:
    ana = make_profile("ana.rios")
    profiles, unit_of_work = InMemoryProfileGateway(ana), FakeUnitOfWork()

    updated = UpdateMyProfile(profiles, unit_of_work).execute(
        ana.id, ProfileChanges(first_name="Ana")
    )

    assert updated == ana
    assert profiles.saved == []
    assert unit_of_work.commits == 0


def test_solo_cambia_la_cuenta_de_quien_pide() -> None:
    """RNF-02: el id sale del token; la otra cuenta queda igual."""
    ana, luis = make_profile("ana.rios"), make_profile("luis.paz")
    profiles = InMemoryProfileGateway(ana, luis)

    UpdateMyProfile(profiles, FakeUnitOfWork()).execute(
        ana.id, ProfileChanges(first_name="Anita")
    )

    assert profiles.get(luis.id) == luis


def test_cuenta_que_ya_no_existe_es_sesion_no_valida() -> None:
    unit_of_work = FakeUnitOfWork()

    with pytest.raises(ProfileNotFoundError):
        UpdateMyProfile(InMemoryProfileGateway(), unit_of_work).execute(
            uuid.uuid4(), ProfileChanges(first_name="Anita")
        )
    assert unit_of_work.commits == 0


def test_rename_no_cambia_el_original() -> None:
    ana = make_profile("ana.rios")

    renamed = ana.rename(
        first_name="Anita", paternal_surname="Ríos", maternal_surname=None
    )

    assert ana.first_name == "Ana"
    assert renamed.first_name == "Anita"
