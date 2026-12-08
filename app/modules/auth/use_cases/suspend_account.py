"""Caso de uso: suspender una cuenta (HU-08 de users, U5b; RN-02, RN-16, RN-17).

Cierra todas sus sesiones y le avisa por correo. Repetirlo no hace nada.
"""

import uuid

from app.modules.auth.use_cases.errors import AccountNotFoundError
from app.modules.auth.use_cases.ports import SessionGateway, UserGateway
from app.modules.auth.use_cases.suspension_mailer import SuspensionMailer
from app.shared.entities.clock import Clock
from app.shared.use_cases.ports import UnitOfWork


class SuspendAccount:
    def __init__(
        self,
        users: UserGateway,
        sessions: SessionGateway,
        unit_of_work: UnitOfWork,
        clock: Clock,
        mailer: SuspensionMailer,
    ) -> None:
        self._users = users
        self._sessions = sessions
        self._unit_of_work = unit_of_work
        self._clock = clock
        self._mailer = mailer

    def execute(self, account_id: uuid.UUID) -> None:
        # Con bloqueo: dos suspensiones a la vez mandan un solo correo.
        user = self._users.get_for_update(account_id)
        if user is None:
            raise AccountNotFoundError
        now = self._clock()
        if not user.suspend(now):
            return
        self._users.save(user)
        self._sessions.revoke_all(user.id, now)
        self._unit_of_work.commit()
        # Un correo sin verificar puede ser de alguien que nunca se registró:
        # no se le avisa de una cuenta que no es suya (D92).
        if user.has_verified_email:
            self._mailer.send(user)
