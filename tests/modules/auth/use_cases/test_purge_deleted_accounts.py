from datetime import timedelta

from app.modules.auth.use_cases.delete_account import DeleteAccountInput
from app.modules.auth.use_cases.purge_deleted_accounts import PurgeDeletedAccounts
from tests.modules.auth.use_cases.conftest import PASSWORD, AuthKit


def _purge(kit: AuthKit) -> int:
    return PurgeDeletedAccounts(kit.users, kit.unit_of_work, kit.clock).execute()


def test_borra_las_de_30_dias_o_mas(kit: AuthKit) -> None:  # RN-14
    ana = kit.add_user()
    kit.delete_account().execute(DeleteAccountInput(ana.id, PASSWORD))
    kit.clock.advance(timedelta(days=30))

    assert _purge(kit) == 1

    assert kit.users.get(ana.id) is None


def test_no_toca_las_de_menos_de_30_dias(kit: AuthKit) -> None:
    ana = kit.add_user()
    kit.delete_account().execute(DeleteAccountInput(ana.id, PASSWORD))
    kit.clock.advance(timedelta(days=29, hours=23))

    assert _purge(kit) == 0

    assert kit.users.get(ana.id) is not None


def test_no_toca_las_activas(kit: AuthKit) -> None:
    ana = kit.add_user()
    kit.clock.advance(timedelta(days=400))

    assert _purge(kit) == 0
    assert kit.users.get(ana.id) is not None


def test_correrla_dos_veces_no_hace_dano(kit: AuthKit) -> None:
    ana = kit.add_user()
    kit.delete_account().execute(DeleteAccountInput(ana.id, PASSWORD))
    kit.clock.advance(timedelta(days=31))

    assert _purge(kit) == 1
    assert _purge(kit) == 0
