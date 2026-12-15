"""Borra los archivos de S3 que ya no tienen foto ni portada (A4a, HU-21, D97).

Quedan así cuando la base falló después de subir, o cuando S3 falló al
borrar después de confirmar. También recoge los de las cuentas purgadas:
auth borra las filas en cascada sin conocer albums (D69).
"""

import itertools
from datetime import timedelta

from app.modules.albums.use_cases.photo_ports import PhotoGateway, PhotoStorage
from app.shared.entities.clock import Clock

PHOTOS_PREFIX = "albums/"
# Un archivo recién subido todavía no tiene su fila: se espera una hora.
MIN_AGE = timedelta(hours=1)
BATCH_SIZE = 1000  # S3 lista y borra de a 1000


class CleanUpStorage:
    def __init__(
        self, photos: PhotoGateway, storage: PhotoStorage, clock: Clock
    ) -> None:
        self._photos = photos
        self._storage = storage
        self._clock = clock

    def execute(self) -> int:
        """Devuelve cuántos archivos borró. Lanza StorageError si S3 falla."""
        old_keys = self._storage.keys_older_than(PHOTOS_PREFIX, self._clock() - MIN_AGE)
        deleted = 0
        for batch in itertools.batched(old_keys, BATCH_SIZE):
            in_use = self._photos.known_keys(batch)
            orphans = [key for key in batch if key not in in_use]
            if orphans:
                self._storage.delete(orphans)
                deleted += len(orphans)
        return deleted
