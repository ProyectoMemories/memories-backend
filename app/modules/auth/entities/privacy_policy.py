"""Entidad PrivacyPolicy: la versión vigente de la política y su texto (RN-50)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PrivacyPolicy:
    # La misma versión que se guarda en el consentimiento al registrarse.
    version: str
    # Markdown sencillo: títulos, párrafos, listas y negritas (D84).
    text: str
