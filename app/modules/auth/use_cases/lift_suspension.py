"""Caso de uso: levantar la suspensión de una cuenta (HU-08 de users, U5b).

No manda correo (RN-16). La persona vuelve a iniciar sesión cuando quiera.
"""

import uuid

from app.modules.auth.use_cases.errors import AccountNotFoundError
from app.modules.auth.use_cases.ports import UserGateway
from app.shared.use_cases.ports import UnitOfWork


class LiftSuspension:
    def __init__(self, users: UserGateway, unit_of_work: UnitOfWork) -> None:
        self._users = users
        self._unit_of_work = unit_of_work

    def execute(self, account_id: uuid.UUID) -> None:
        user = self._users.get_for_update(account_id)
        if user is None:
            raise AccountNotFoundError
        if user.lift_suspension():
            self._users.save(user)
            self._unit_of_work.commit()
