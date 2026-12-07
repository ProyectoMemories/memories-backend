"""Caso de uso: eliminar mi cuenta (HU-05 de users, U4; RF-26, RN-14, D88).

La cuenta queda pendiente de eliminación y se cierran todas sus sesiones.
Iniciar sesión dentro de los 30 días la cancela (`User.admit_login`); pasado
el plazo la borra `PurgeDeletedAccounts` (D89).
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
class DeleteAccountInput:
    user_id: uuid.UUID
    current_password: str


class DeleteAccount:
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

    def execute(self, data: DeleteAccountInput) -> None:
        """Pide la contraseña actual (D88); cierra todas las sesiones, también esta."""
        user = self._users.get_for_update(data.user_id)
        # Doble toque: la segunda petición encuentra la cuenta ya pendiente y
        # sin sesiones; es una sesión cerrada (401), como al desactivar.
        if user is None or not user.is_active:
            raise NotAuthenticatedError
        ensure_current_password(self._hasher, user, data.current_password)
        now = self._clock()
        user.request_deletion(now)
        self._users.save(user)
        self._sessions.revoke_all(user.id, now)
        self._unit_of_work.commit()
