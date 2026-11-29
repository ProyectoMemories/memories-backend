"""Cargador de la política de privacidad (D84)."""

from pathlib import Path

import pytest

from app.modules.auth.adapters.services.privacy_policy_files import (
    PrivacyPolicyNotFoundError,
    load_privacy_policy,
)


def test_lee_la_version_vigente_del_repositorio() -> None:
    policy = load_privacy_policy("2026-11-borrador")

    assert policy.version == "2026-11-borrador"
    assert policy.text.startswith("# Política de privacidad de Memories")
    # Mientras sea borrador, lo dice en su primera línea de texto (D84).
    assert "BORRADOR NO REVISADO POR UN ABOGADO" in policy.text


def test_version_sin_archivo_dice_cual_falta(tmp_path: Path) -> None:
    with pytest.raises(PrivacyPolicyNotFoundError, match="2099-01"):
        load_privacy_policy("2099-01", directory=tmp_path)


@pytest.mark.parametrize(
    "version", ["../secreto", "a/b", "a\\b", "..", ".oculta", "", "v1\n"]
)
def test_version_que_saldria_de_la_carpeta_se_rechaza(version: str) -> None:
    with pytest.raises(PrivacyPolicyNotFoundError, match="inválida"):
        load_privacy_policy(version)
