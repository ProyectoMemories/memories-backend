"""Comando: correr la purga de cuentas eliminadas una vez (RN-14, D89).

    docker compose exec api python -m app.modules.auth.frameworks.purge_accounts

La API ya la corre sola cada `ACCOUNT_PURGE_INTERVAL_MINUTES`; esto sirve para
correrla a mano.
"""

import logging

from app.modules.auth.frameworks.account_purge import purge_once
from app.shared.frameworks.config import DatabaseSettings
from app.shared.frameworks.database import create_sessionmaker


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    settings = DatabaseSettings()  # type: ignore[call-arg]  # lee DATABASE_URL
    sessions = create_sessionmaker(settings.database_url)
    try:
        return purge_once(sessions)
    finally:
        # Un comando que termina cierra sus conexiones.
        sessions.kw["bind"].dispose()


if __name__ == "__main__":
    main()
