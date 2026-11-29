"""Caso de uso: leer la política de privacidad vigente (HU-01 de privacy-policy, D84).

La política se carga una vez al arrancar; aquí solo se entrega. Es la misma
que usa RegisterUser para guardar la versión aceptada (RN-50).
"""

from app.modules.auth.entities.privacy_policy import PrivacyPolicy


class GetPrivacyPolicy:
    def __init__(self, policy: PrivacyPolicy) -> None:
        self._policy = policy

    def execute(self) -> PrivacyPolicy:
        return self._policy
