"""Caso de uso: desactivar mi cuenta (HU-04 de users, U3; RF-25, RN-68, D87).

La cuenta queda desactivada y se cierran todas sus sesiones. Iniciar sesión la
reactiva (`User.admit_login`).
"""

import uuid
from dataclasses import dataclass

from app.modules.auth.use_cases.errors import NotAuthenticatedError
from app.modules.auth.use_cases.password_check import ensure_current_password
from app.modules.auth.use_cases.ports import (
    PasswordHasher,
    SessionGateway,
    UserGateway,
)
from app.shared.entities.clock import Clock
from app.shared.use_cases.ports import UnitOfWork


@dataclass(frozen=True)
class DeactivateAccountInput:
    user_id: uuid.UUID
    current_password: str


class DeactivateAccount:
    def __init__(
        self,
        users: UserGateway,
        sessions: SessionGateway,
        unit_of_work: UnitOfWork,
        hasher: PasswordHasher,
        clock: Clock,
    ) -> None:
        self._users = users
        self._sessions = sessions
        self._unit_of_work = unit_of_work
        self._hasher = hasher
        self._clock = clock

    def execute(self, data: DeactivateAccountInput) -> None:
        """Pide la contraseña actual (D87); cierra todas las sesiones, también esta."""
        user = self._users.get_for_update(data.user_id)
        # Con un doble toque, la segunda petición espera el bloqueo y encuentra
        # la cuenta ya desactivada y sin sesiones: es una sesión cerrada (401).
        if user is None or not user.is_active:
            raise NotAuthenticatedError
        ensure_current_password(self._hasher, user, data.current_password)
        user.deactivate()
        self._users.save(user)
        self._sessions.revoke_all(user.id, self._clock())
        self._unit_of_work.commit()
