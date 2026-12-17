"""Caché de lugares: en memoria y en Redis real (D99 P1, D77)."""

import uuid
from decimal import Decimal

import redis

from app.modules.albums.adapters.services.place_cache import (
    KEY_PREFIX,
    PAUSE_AFTER_FAILURE_SECONDS,
    InMemoryPlaceCache,
    RedisPlaceCache,
)
from app.modules.albums.entities.place import Place

SECRET = b"clave-de-prueba"
LIMA = Place("Lima", "Lima, Perú", Decimal("-12.046400"), Decimal("-77.042800"))


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def _key() -> str:
    return f"search:prueba {uuid.uuid4()}"


def test_en_memoria_guarda_y_vence() -> None:
    clock = Clock()
    cache = InMemoryPlaceCache(ttl_seconds=10, clock=clock)
    cache.put("search:lima", [LIMA])

    assert cache.get("search:lima") == [LIMA]
    clock.now = 10
    assert cache.get("search:lima") is None


def test_en_memoria_al_llenarse_sale_la_mas_vieja() -> None:
    cache = InMemoryPlaceCache(max_entries=2)
    for key in ("a", "b", "c"):
        cache.put(key, [LIMA])
    assert cache.get("a") is None
    assert cache.get("c") == [LIMA]


def test_en_redis_guarda_con_vencimiento_y_sin_la_busqueda_legible(
    redis_client: redis.Redis,
) -> None:
    cache = RedisPlaceCache(redis_client, InMemoryPlaceCache(), SECRET)
    key = _key()

    cache.put(key, [LIMA])

    assert cache.get(key) == [LIMA]
    name = cache._redis_key(key)
    assert name.startswith(KEY_PREFIX) and "prueba" not in name
    other = RedisPlaceCache(redis_client, InMemoryPlaceCache(), b"otra-clave")
    assert other._redis_key(key) != name  # sin la clave no se reconstruye
    assert 0 < redis_client.ttl(name) <= 24 * 60 * 60
    redis_client.delete(name)


def test_una_lista_vacia_tambien_se_guarda(redis_client: redis.Redis) -> None:
    cache = RedisPlaceCache(redis_client, InMemoryPlaceCache(), SECRET)
    key = _key()
    cache.put(key, [])
    assert cache.get(key) == []
    redis_client.delete(cache._redis_key(key))


def test_algo_raro_en_redis_se_ignora(redis_client: redis.Redis) -> None:
    cache = RedisPlaceCache(redis_client, InMemoryPlaceCache(), SECRET)
    key = _key()
    redis_client.set(
        cache._redis_key(key), '[{"name": "x", "latitude": "nada"}]', ex=60
    )
    assert cache.get(key) is None
    redis_client.delete(cache._redis_key(key))


class DownRedis:
    """Un Redis caído que cuenta cuántas veces se le intentó usar."""

    def __init__(self) -> None:
        self.calls = 0

    def get(self, name: str) -> bytes | None:
        self.calls += 1
        raise redis.ConnectionError("apagado")

    def set(self, name: str, value: str, ex: int) -> None:
        self.calls += 1
        raise redis.ConnectionError("apagado")


def test_sin_redis_usa_la_memoria_y_hace_una_pausa() -> None:
    down = DownRedis()
    clock = Clock()
    fallback = InMemoryPlaceCache()
    cache = RedisPlaceCache(down, fallback, SECRET, clock=clock)  # type: ignore[arg-type]

    cache.put("search:lima", [LIMA])
    assert cache.get("search:lima") == [LIMA]  # en pausa: ni lo intenta

    assert fallback.get("search:lima") == [LIMA]
    assert down.calls == 1
    clock.now = PAUSE_AFTER_FAILURE_SECONDS + 1
    assert cache.get("search:lima") == [LIMA]  # vuelve a probar y cae a memoria
    assert down.calls == 2
