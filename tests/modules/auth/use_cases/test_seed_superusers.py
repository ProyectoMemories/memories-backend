from dataclasses import replace
from datetime import date

from app.modules.auth.entities.user import AccountStatus
from app.modules.auth.use_cases.seed_superusers import SuperuserEntry
from tests.modules.auth.use_cases.conftest import PASSWORD, AuthKit

ENTRY = SuperuserEntry(
    username="vic.admin",
    email="vic@correo.com",
    password="otra clave larga",
    first_name="Victor",
    paternal_surname="Vergara",
    maternal_surname=None,
    birth_date=date(2000, 1, 31),
)


def test_crea_la_cuenta_activa_verificada_y_con_la_politica(kit: AuthKit) -> None:
    result = kit.seed_superusers().execute([ENTRY])

    user = kit.users.get_by_email("vic@correo.com")
    assert user is not None
    assert user.is_superuser is True
    assert user.status is AccountStatus.ACTIVE
    assert user.email_verified_at == kit.clock()
    assert user.password_hash == kit.hasher.hash("otra clave larga")
    assert [c.policy_version for c in kit.users.consents] == ["2026-11-borrador"]
    assert result.created == ["vic.admin"]
    assert kit.unit_of_work.commits == 1


def test_un_correo_existente_solo_recibe_el_rol(kit: AuthKit) -> None:
    ana = kit.add_user()

    result = kit.seed_superusers().execute([replace(ENTRY, email=ana.email)])

    saved = kit.users.get(ana.id)
    assert saved is not None
    assert saved.is_superuser is True
    assert saved.password_hash == kit.hasher.hash(PASSWORD)  # no se cambia
    assert saved.username == "ana.rios"
    assert result.promoted == ["ana.rios"]


def test_quien_ya_no_esta_en_el_archivo_pierde_el_rol(kit: AuthKit) -> None:
    ana = kit.add_user()
    ana.promote_to_superuser()
    kit.users.save(ana)

    result = kit.seed_superusers().execute([ENTRY])

    saved = kit.users.get(ana.id)
    assert saved is not None
    assert saved.is_superuser is False
    assert result.demoted == ["ana.rios"]


def test_correrlo_dos_veces_no_cambia_nada(kit: AuthKit) -> None:
    kit.seed_superusers().execute([ENTRY])

    result = kit.seed_superusers().execute([ENTRY])

    assert (result.created, result.promoted, result.demoted) == ([], [], [])
    assert len(kit.users.users) == 1


def test_un_usuario_de_otra_cuenta_se_salta_y_sigue_con_las_demas(
    kit: AuthKit,
) -> None:
    kit.add_user()
    taken = replace(ENTRY, username="ana.rios", email="otro@correo.com")

    result = kit.seed_superusers().execute([taken, ENTRY])

    assert result.skipped == [("ana.rios", "el usuario ya es de otra cuenta")]
    assert result.created == ["vic.admin"]


def test_contrasena_corta_o_menor_de_14_se_saltan_sin_la_contrasena(
    kit: AuthKit,
) -> None:
    short = replace(ENTRY, username="corta", email="c@correo.com", password="abc")
    young = replace(
        ENTRY, username="joven", email="j@correo.com", birth_date=date(2020, 1, 1)
    )

    result = kit.seed_superusers().execute([short, young])

    assert [username for username, _ in result.skipped] == ["corta", "joven"]
    assert all("abc" not in reason for _, reason in result.skipped)
    assert kit.users.users == {}


def test_sin_entradas_quita_el_rol_a_todos(kit: AuthKit) -> None:
    kit.seed_superusers().execute([ENTRY])

    result = kit.seed_superusers().execute([])

    assert result.demoted == ["vic.admin"]


def test_sin_degradar_nadie_pierde_el_rol(kit: AuthKit) -> None:
    kit.seed_superusers().execute([ENTRY])

    result = kit.seed_superusers().execute([], demote_missing=False)

    assert result.demoted == []
    assert kit.users.list_superusers()[0].username == "vic.admin"


def test_una_cuenta_sin_verificar_con_ese_correo_no_recibe_el_rol(
    kit: AuthKit,
) -> None:
    ana = kit.add_user(status=AccountStatus.UNVERIFIED)

    result = kit.seed_superusers().execute([replace(ENTRY, email=ana.email)])

    saved = kit.users.get(ana.id)
    assert saved is not None
    assert saved.is_superuser is False
    assert result.skipped == [("vic.admin", "la cuenta existe sin verificar")]


def test_una_cuenta_suspendida_sin_verificar_no_recibe_el_rol(
    kit: AuthKit,
) -> None:  # D92: al levantar la suspensión volvería a "sin verificar"
    ana = kit.add_user(status=AccountStatus.SUSPENDED, verified=False)

    result = kit.seed_superusers().execute([replace(ENTRY, email=ana.email)])

    saved = kit.users.get(ana.id)
    assert saved is not None
    assert saved.is_superuser is False
    assert result.skipped == [("vic.admin", "la cuenta existe sin verificar")]
