"""Turno del buscador de lugares en Redis real: 1 consulta por segundo (D99)."""

import time
import uuid

import redis

from app.modules.albums.adapters.services.geocoder_turns import (
    KEY_PREFIX,
    PAUSE_AFTER_FAILURE_SECONDS,
    RedisTurns,
)
from app.shared.adapters.rate_limit import InMemoryRateLimiter


def _turns(client: redis.Redis, milliseconds: int = 1000) -> RedisTurns:
    fallback = InMemoryRateLimiter(limit=1, window_seconds=1)
    return RedisTurns(client, fallback, turn_milliseconds=milliseconds)


def test_el_segundo_espera_lo_que_le_queda_al_primero(
    redis_client: redis.Redis,
) -> None:
    turns, key = _turns(redis_client), f"prueba:{uuid.uuid4()}"

    assert turns.hit(key) is None
    wait = turns.hit(key)

    assert wait is not None and 0 < wait <= 1
    assert 0 < redis_client.pttl(KEY_PREFIX + key) <= 1000
    redis_client.delete(KEY_PREFIX + key)


def test_al_vencer_el_turno_hay_otro(redis_client: redis.Redis) -> None:
    turns, key = _turns(redis_client, milliseconds=50), f"prueba:{uuid.uuid4()}"
    assert turns.hit(key) is None
    wait = turns.hit(key)
    assert wait is not None

    time.sleep(wait + 0.02)
    assert turns.hit(key) is None
    redis_client.delete(KEY_PREFIX + key)


class DownRedis:
    def __init__(self) -> None:
        self.calls = 0

    def set(self, *args: object, **kwargs: object) -> None:
        self.calls += 1
        raise redis.ConnectionError("apagado")


def test_sin_redis_cuenta_en_memoria_y_hace_una_pausa() -> None:
    now = [0.0]
    down = DownRedis()
    fallback = InMemoryRateLimiter(limit=1, window_seconds=1, clock=lambda: now[0])
    turns = RedisTurns(down, fallback, clock=lambda: now[0])  # type: ignore[arg-type]

    assert turns.hit("geocoder") is None
    assert turns.hit("geocoder") is not None  # en memoria, también 1 por segundo
    assert down.calls == 1
    now[0] = PAUSE_AFTER_FAILURE_SECONDS + 1
    assert turns.hit("geocoder") is None
    assert down.calls == 2
