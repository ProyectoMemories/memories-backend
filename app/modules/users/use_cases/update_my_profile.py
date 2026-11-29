"""Caso de uso: editar mi nombre y mis apellidos (HU-02, RF-04, D83).

Igual que ver el perfil, recibe el id que sale del token: no hay forma de
nombrar otra cuenta (RNF-02). La fecha de nacimiento no llega hasta aquí
(RN-71): el controller la rechaza.
"""

import uuid
from dataclasses import dataclass
from enum import Enum

from app.modules.users.entities.profile import Profile
from app.modules.users.use_cases.errors import ProfileNotFoundError
from app.modules.users.use_cases.ports import ProfileGateway
from app.shared.use_cases.ports import UnitOfWork


class Unchanged(Enum):
    UNCHANGED = "unchanged"


# "No lo envió": distinto de None, que en el apellido materno significa quitarlo.
UNCHANGED = Unchanged.UNCHANGED


@dataclass(frozen=True)
class ProfileChanges:
    first_name: str | Unchanged = UNCHANGED
    paternal_surname: str | Unchanged = UNCHANGED
    maternal_surname: str | None | Unchanged = UNCHANGED


class UpdateMyProfile:
    def __init__(self, profiles: ProfileGateway, unit_of_work: UnitOfWork) -> None:
        self._profiles = profiles
        self._unit_of_work = unit_of_work

    def execute(self, user_id: uuid.UUID, changes: ProfileChanges) -> Profile:
        profile = self._profiles.get_for_update(user_id)
        if profile is None:
            raise ProfileNotFoundError
        updated = profile.rename(
            first_name=_pick(changes.first_name, profile.first_name),
            paternal_surname=_pick(changes.paternal_surname, profile.paternal_surname),
            maternal_surname=_pick(changes.maternal_surname, profile.maternal_surname),
        )
        if updated != profile:
            self._profiles.save(updated)
            self._unit_of_work.commit()
        return updated


def _pick[T](new: T | Unchanged, current: T) -> T:
    return current if isinstance(new, Unchanged) else new
