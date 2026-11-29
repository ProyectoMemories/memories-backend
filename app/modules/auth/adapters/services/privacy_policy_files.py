"""Lee el texto de cada versión de la política de privacidad (D84).

Un archivo por versión en privacy_policies/<versión>.md. Se lee al arrancar:
si falta, la API no arranca, porque no se puede pedir aceptar una versión que
nadie puede leer.
"""

import re
from pathlib import Path

from app.modules.auth.entities.privacy_policy import PrivacyPolicy

_POLICIES_DIR = Path(__file__).with_name("privacy_policies")
# Solo letras, números, '.', '_' y '-': la versión no puede salir de la carpeta.
_VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class PrivacyPolicyNotFoundError(Exception):
    """PRIVACY_POLICY_VERSION nombra una versión sin texto o con nombre inválido."""


def load_privacy_policy(version: str, directory: Path = _POLICIES_DIR) -> PrivacyPolicy:
    if not _VERSION.fullmatch(version) or ".." in version:
        raise PrivacyPolicyNotFoundError(f"Versión de política inválida: {version!r}")
    path = directory / f"{version}.md"
    if not path.is_file():
        raise PrivacyPolicyNotFoundError(
            f"Falta el texto de la política {version!r}: {path}"
        )
    return PrivacyPolicy(version=version, text=path.read_text(encoding="utf-8"))
