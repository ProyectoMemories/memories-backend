"""Caso de uso: cambiar mi nombre de usuario (HU-03 de users, RN-09, D83).

El usuario es credencial (se entra con él, RN-06), por eso lo cambia auth y no
users (D81). El formato de RN-10 lo revisa el controller; que nadie más lo use
lo garantiza la restricción única de la base.
"""

import uuid
from dataclasses import dataclass

from app.modules.auth.use_cases.errors import NotAuthenticatedError
from app.modules.auth.use_cases.ports import UserGateway
from app.shared.use_cases.ports import UnitOfWork


@dataclass(frozen=True)
class ChangeUsernameInput:
    user_id: uuid.UUID
    username: str


class ChangeUsername:
    def __init__(self, users: UserGateway, unit_of_work: UnitOfWork) -> None:
        self._users = users
        self._unit_of_work = unit_of_work

    def execute(self, data: ChangeUsernameInput) -> None:
        """Guarda el usuario nuevo; la sesión sigue abierta (el token lleva el id)."""
        user = self._users.get_for_update(data.user_id)
        if user is None:
            raise NotAuthenticatedError
        if user.username == data.username:
            return
        user.change_username(data.username)
        # Lanza UsernameTakenError si otra cuenta lo usa (sin mayúsculas).
        self._users.save(user)
        self._unit_of_work.commit()
