"""Aplica el archivo de superusuarios (D90). Lo usan el comando
`seed_superusers` y la API al arrancar. Cada corrida abre su propia sesión.

El log dice qué pasó por nombre de usuario; nunca escribe contraseñas.
"""

import logging
from pathlib import Path

from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session, sessionmaker

from app.modules.auth.adapters.controllers.superusers_file import (
    SuperusersFileError,
    parse_superusers,
)
from app.modules.auth.adapters.gateways.user_gateway import SqlUserGateway
from app.modules.auth.adapters.services.argon2_password_hasher import (
    Argon2PasswordHasher,
)
from app.modules.auth.adapters.services.common_passwords import load_common_passwords
from app.modules.auth.entities.password_policy import PasswordPolicy
from app.modules.auth.use_cases.seed_superusers import SeedResult, SeedSuperusers
from app.shared.adapters.sql_unit_of_work import SqlUnitOfWork
from app.shared.entities.clock import Clock, utc_now

logger = logging.getLogger(__name__)


def seed_from_file(
    sessions: sessionmaker[Session],
    path: Path,
    privacy_policy_version: str,
    clock: Clock = utc_now,
) -> SeedResult | None:
    """Crea o actualiza los superusuarios. Devuelve None si no pudo leer el
    archivo o la base todavía no tiene tablas; en ese caso no cambia nada."""
    try:
        entries, errors = parse_superusers(path.read_text(encoding="utf-8"))
    except (OSError, SuperusersFileError) as error:
        logger.error("Superusuarios: no se pudo usar %s: %s", path, error)
        return None
    for label, reason in errors:
        logger.error("Superusuarios: se salta la %s: %s", label, reason)
    try:
        with sessions() as session:
            seed = SeedSuperusers(
                SqlUserGateway(session),
                SqlUnitOfWork(session),
                Argon2PasswordHasher(),
                PasswordPolicy(load_common_passwords()),
                privacy_policy_version,
                clock,
            )
            result = seed.execute(entries, demote_missing=not errors)
    except ProgrammingError:
        logger.warning(
            "Superusuarios: la base no tiene tablas. Corre `alembic upgrade head`"
            " y después el comando seed_superusers."
        )
        return None
    _log(result, errors)
    return result


def _log(result: SeedResult, errors: list[tuple[str, str]]) -> None:
    for username, reason in result.skipped:
        logger.error("Superusuarios: se salta %s: %s", username, reason)
    if errors:
        logger.warning(
            "Superusuarios: como hay entradas con errores, nadie perdió el rol."
        )
    logger.info(
        "Superusuarios: %d creados, %d promovidos, %d degradados, %d saltados",
        len(result.created),
        len(result.promoted),
        len(result.demoted),
        len(result.skipped) + len(errors),
    )
