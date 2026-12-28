"""Corre la purga de cuentas eliminadas (RN-14, D89): una vez o cada cierto tiempo.

La usan el comando `purge_accounts` (a mano) y la API al arrancar (cada
`ACCOUNT_PURGE_INTERVAL_MINUTES`). Cada corrida abre su propia sesión de base.
"""

import logging

from sqlalchemy.orm import Session, sessionmaker

from app.modules.auth.adapters.gateways.user_gateway import SqlUserGateway
from app.modules.auth.use_cases.purge_deleted_accounts import PurgeDeletedAccounts
from app.shared.adapters.sql_unit_of_work import SqlUnitOfWork
from app.shared.entities.clock import Clock, utc_now
from app.shared.frameworks.periodic import run_periodically

logger = logging.getLogger(__name__)


def purge_once(sessions: sessionmaker[Session], clock: Clock = utc_now) -> int:
    """Borra las cuentas vencidas y devuelve cuántas. Solo se registra el número."""
    with sessions() as session:
        purge = PurgeDeletedAccounts(
            SqlUserGateway(session), SqlUnitOfWork(session), clock
        )
        purged = purge.execute()
    logger.info("Purga de cuentas eliminadas: %d borradas", purged)
    return purged


async def purge_periodically(
    sessions: sessionmaker[Session], interval_minutes: int
) -> None:
    """Corre la purga al arrancar y luego cada `interval_minutes`, hasta que la
    API se apaga: la purga es idempotente."""
    await run_periodically(
        lambda: purge_once(sessions),
        interval_minutes,
        "La purga de cuentas eliminadas",
        logger,
    )
