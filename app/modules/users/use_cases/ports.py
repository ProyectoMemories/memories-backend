"""Puertos de users: lo que los interactores necesitan del exterior."""

import uuid
from typing import Protocol

from app.modules.users.entities.profile import Profile


class ProfileGateway(Protocol):
    def get(self, user_id: uuid.UUID) -> Profile | None: ...

    def get_for_update(self, user_id: uuid.UUID) -> Profile | None:
        """Como get, pero bloquea la fila hasta confirmar."""
        ...

    def save(self, profile: Profile) -> None:
        """Guarda el nombre y los apellidos; nunca el usuario ni el correo."""
        ...
