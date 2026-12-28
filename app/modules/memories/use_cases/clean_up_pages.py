"""Borra de S3 las páginas que ya no tienen fila (design §4).

Quedan así cuando la generación falló a mitad de camino, cuando S3 falló al
borrar un recuerdo después de confirmar, o cuando se borró el álbum o la
cuenta: la base borra las filas en cascada sin conocer S3.
"""

import itertools
from datetime import timedelta

from app.modules.memories.entities.memory import PAGES_PREFIX
from app.modules.memories.use_cases.page_ports import (
    PageStorage,
)
from app.modules.memories.use_cases.ports import (
    MemoryGateway,
)
from app.shared.entities.clock import Clock

# Una página recién subida no tiene fila hasta que termina el recuerdo, y la
# generación puede tardar hasta MEMORY_GENERATION_TIMEOUT_MINUTES: se espera
# una hora, como con las fotos.
MIN_AGE = timedelta(hours=1)
BATCH_SIZE = 1000  # S3 lista y borra de a 1000


class CleanUpPages:
    def __init__(
        self, memories: MemoryGateway, storage: PageStorage, clock: Clock
    ) -> None:
        self._memories = memories
        self._storage = storage
        self._clock = clock

    def execute(self) -> int:
        """Devuelve cuántos archivos borró. Lanza PageStorageError si S3 falla."""
        old_keys = self._storage.keys_older_than(PAGES_PREFIX, self._clock() - MIN_AGE)
        deleted = 0
        for batch in itertools.batched(old_keys, BATCH_SIZE):
            in_use = self._memories.known_keys(batch)
            orphans = [key for key in batch if key not in in_use]
            if orphans:
                self._storage.delete(orphans)
                deleted += len(orphans)
        return deleted
