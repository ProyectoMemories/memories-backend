"""Una tarea que corre al arrancar la API y luego cada cierto tiempo.

La usan la purga de cuentas (auth) y las limpiezas de fotos (albums) y de
páginas (memories).
"""

import asyncio
import logging
from collections.abc import Callable


async def run_periodically(
    job: Callable[[], object],
    interval_minutes: int,
    name: str,
    logger: logging.Logger,
) -> None:
    """Corre `job` hasta que la API se apaga. Un fallo (S3 o la base caídos)
    se registra en el logger del módulo y se reintenta en la siguiente
    vuelta: las tareas que la usan son idempotentes."""
    while True:
        try:
            # boto3 y la base son síncronos: en un hilo, para no frenar la API.
            await asyncio.to_thread(job)
        except Exception:
            logger.exception("%s falló; se reintenta", name)
        await asyncio.sleep(interval_minutes * 60)
