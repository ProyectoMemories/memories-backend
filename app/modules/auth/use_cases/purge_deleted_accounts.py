"""Caso de uso: borrar las cuentas que pidieron eliminarse hace 30 días o más.

RN-14 (el plazo), RN-15 (sus recuerdos en álbumes ajenos se quedan sin autor)
y D89 (lo corre la propia API cada cierto tiempo, o un comando a mano).
"""

from app.modules.auth.entities.user import DELETION_GRACE_PERIOD
from app.modules.auth.use_cases.ports import UserGateway
from app.shared.entities.clock import Clock
from app.shared.use_cases.ports import UnitOfWork


class PurgeDeletedAccounts:
    def __init__(self, users: UserGateway, unit_of_work: UnitOfWork, clock: Clock):
        self._users = users
        self._unit_of_work = unit_of_work
        self._clock = clock

    def execute(self) -> int:
        """Devuelve cuántas cuentas borró. Correrla dos veces no hace daño."""
        cutoff = self._clock() - DELETION_GRACE_PERIOD
        purged = self._users.delete_pending_deletion_before(cutoff)
        self._unit_of_work.commit()
        return purged
