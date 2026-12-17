"""Turno para consultar al buscador de lugares: 1 por segundo para toda la API
(política de Nominatim, D99 P1).

En Redis, un turno es la clave `memories:geocoder:turn:{key}` creada con
`SET NX PX 1000`: quien la crea consulta; los demás esperan lo que le queda
(`PTTL`, en milisegundos). Así nunca salen dos consultas en el mismo segundo,
cosa que una ventana fija sí permite en el borde entre dos ventanas.

Si Redis no responde, se cuenta en memoria con una ventana deslizante (D77) y
se deja de intentar con Redis durante una pausa.
"""

import logging
import time
from collections.abc import Callable

import redis

from app.modules.albums.use_cases.place_ports import Turns

KEY_PREFIX = "memories:geocoder:turn:"
TURN_MILLISECONDS = 1000
PAUSE_AFTER_FAILURE_SECONDS = 30

logger = logging.getLogger(__name__)


class RedisTurns:
    def __init__(
        self,
        client: redis.Redis,
        fallback: Turns,
        turn_milliseconds: int = TURN_MILLISECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client = client
        self._fallback = fallback
        self._turn = turn_milliseconds
        self._clock = clock
        self._redis_paused_until = 0.0

    def hit(self, key: str) -> float | None:
        if self._clock() < self._redis_paused_until:
            return self._fallback.hit(key)
        try:
            return self._take(KEY_PREFIX + key)
        except redis.RedisError as error:
            self._redis_paused_until = self._clock() + PAUSE_AFTER_FAILURE_SECONDS
            logger.warning(
                "Redis no responde; durante %s s el turno del buscador de lugares "
                "se cuenta en memoria: %s",
                PAUSE_AFTER_FAILURE_SECONDS,
                error,
            )
            return self._fallback.hit(key)

    def _take(self, name: str) -> float | None:
        if self._client.set(name, 1, nx=True, px=self._turn):
            return None
        left = int(self._client.pttl(name))
        # -2: venció entre SET y PTTL; -1 no pasa (siempre se crea con PX).
        return max(left, 1) / 1000
