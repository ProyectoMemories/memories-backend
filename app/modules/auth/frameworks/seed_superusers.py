"""Comando: crear o actualizar los superusuarios de `superusers.json` (D90).

    docker compose exec api python -m app.modules.auth.frameworks.seed_superusers

La API ya lo hace sola al arrancar; esto sirve después de limpiar la base y
migrar, o al cambiar el archivo sin reiniciar.
"""

import logging
import sys
from pathlib import Path

from app.modules.auth.frameworks.superuser_seed import seed_from_file
from app.shared.frameworks.config import Settings
from app.shared.frameworks.database import create_sessionmaker


def main() -> int:
    """Devuelve el código de salida: 1 si no se pudo aplicar el archivo."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    settings = Settings()  # type: ignore[call-arg]  # lee las variables de entorno
    if not settings.superusers_file:
        logging.getLogger(__name__).error(
            "Falta SUPERUSERS_FILE: no hay archivo de superusuarios que leer."
        )
        return 1
    sessions = create_sessionmaker(settings.database_url)
    try:
        result = seed_from_file(
            sessions, Path(settings.superusers_file), settings.privacy_policy_version
        )
    finally:
        # Un comando que termina cierra sus conexiones.
        sessions.kw["bind"].dispose()
    return 0 if result is not None else 1


if __name__ == "__main__":
    sys.exit(main())
