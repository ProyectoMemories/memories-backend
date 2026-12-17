"""Caché de las respuestas del buscador de lugares: 24 h (D99 P1).

En Redis, compartida por todos los procesos; si Redis no responde, en la
memoria del proceso, como el límite de intentos (D77). La clave es un HMAC
de la búsqueda con SECRET_KEY: lo que alguien buscó no queda legible en Redis
ni se puede averiguar probando textos sin esa clave.
"""

import hashlib
import hmac
import json
import logging
import time
from collections import OrderedDict
from collections.abc import Callable
from decimal import Decimal
from threading import Lock

import redis

from app.modules.albums.entities.place import Place

TTL_SECONDS = 24 * 60 * 60
KEY_PREFIX = "memories:places:"
PAUSE_AFTER_FAILURE_SECONDS = 30
MAX_ENTRIES_IN_MEMORY = 1000

logger = logging.getLogger(__name__)


class InMemoryPlaceCache:
    """Hasta 1000 respuestas; al llenarse sale la más vieja."""

    def __init__(
        self,
        ttl_seconds: float = TTL_SECONDS,
        max_entries: int = MAX_ENTRIES_IN_MEMORY,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ttl = ttl_seconds
        self._max = max_entries
        self._clock = clock
        self._saved: OrderedDict[str, tuple[float, list[Place]]] = OrderedDict()
        self._lock = Lock()  # los endpoints síncronos corren en varios hilos

    def get(self, key: str) -> list[Place] | None:
        with self._lock:
            entry = self._saved.get(key)
            if entry is None:
                return None
            expires_at, places = entry
            if self._clock() >= expires_at:
                del self._saved[key]
                return None
            return places

    def put(self, key: str, places: list[Place]) -> None:
        with self._lock:
            self._saved[key] = (self._clock() + self._ttl, places)
            self._saved.move_to_end(key)
            while len(self._saved) > self._max:
                self._saved.popitem(last=False)


class RedisPlaceCache:
    def __init__(
        self,
        client: redis.Redis,
        fallback: InMemoryPlaceCache,
        secret: bytes,
        ttl_seconds: int = TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client = client
        self._fallback = fallback
        self._ttl = ttl_seconds
        self._clock = clock
        self._secret = secret
        self._redis_paused_until = 0.0

    def get(self, key: str) -> list[Place] | None:
        if self._paused():
            return self._fallback.get(key)
        try:
            raw = self._client.get(self._redis_key(key))
        except redis.RedisError as error:
            self._pause(error)
            return self._fallback.get(key)
        if raw is None:
            return None
        try:
            return [_from_json(item) for item in json.loads(raw)]
        except (ValueError, KeyError, TypeError, ArithmeticError):
            return None  # algo que no escribimos nosotros: se vuelve a buscar

    def put(self, key: str, places: list[Place]) -> None:
        if self._paused():
            self._fallback.put(key, places)
            return
        data = json.dumps([_to_json(place) for place in places])
        try:
            self._client.set(self._redis_key(key), data, ex=self._ttl)
        except redis.RedisError as error:
            self._pause(error)
            self._fallback.put(key, places)

    def _redis_key(self, key: str) -> str:
        digest = hmac.new(self._secret, key.encode(), hashlib.sha256).hexdigest()
        return KEY_PREFIX + digest

    def _paused(self) -> bool:
        return self._clock() < self._redis_paused_until

    def _pause(self, error: redis.RedisError) -> None:
        self._redis_paused_until = self._clock() + PAUSE_AFTER_FAILURE_SECONDS
        logger.warning(
            "Redis no responde; durante %s s la caché de lugares va en memoria: %s",
            PAUSE_AFTER_FAILURE_SECONDS,
            error,
        )


def _to_json(place: Place) -> dict[str, str]:
    return {
        "name": place.name,
        "detail": place.detail,
        "latitude": str(place.latitude),
        "longitude": str(place.longitude),
    }


def _from_json(item: dict[str, str]) -> Place:
    return Place(
        item["name"],
        item["detail"],
        Decimal(item["latitude"]),
        Decimal(item["longitude"]),
    )
