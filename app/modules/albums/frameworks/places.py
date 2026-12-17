"""Lo que necesita el buscador de lugares (A4b, D99 P1), armado una vez al
arrancar la API y compartido por todas las peticiones."""

from dataclasses import dataclass

import redis

from app.modules.albums.adapters.services.geocoder_turns import RedisTurns
from app.modules.albums.adapters.services.nominatim_geocoder import NominatimGeocoder
from app.modules.albums.adapters.services.place_cache import (
    InMemoryPlaceCache,
    RedisPlaceCache,
)
from app.modules.albums.use_cases.place_ports import Geocoder, PlaceCache, Turns
from app.shared.adapters.rate_limit import InMemoryRateLimiter
from app.shared.frameworks.config import Settings


@dataclass(frozen=True)
class PlaceServices:
    geocoder: Geocoder
    cache: PlaceCache
    turns: Turns  # 1 consulta por segundo para toda la API


def build_place_services(
    settings: Settings,
    redis_client: redis.Redis | None,
    app_version: str,
    geocoder: Geocoder | None,
) -> PlaceServices:
    """Nominatim (o el que diga GEOCODER_BASE_URL), la caché y el turno en
    Redis si hay; sin Redis, en memoria (D77). `geocoder` lo cambian las
    pruebas: nunca llaman a Nominatim de verdad."""
    cache: PlaceCache = InMemoryPlaceCache()
    turns: Turns = InMemoryRateLimiter(limit=1, window_seconds=1)
    if redis_client is not None:
        # La clave de la caché lleva un HMAC con SECRET_KEY: sin ella no se
        # puede averiguar qué se buscó probando textos.
        secret = settings.secret_key.encode()
        cache = RedisPlaceCache(redis_client, InMemoryPlaceCache(), secret)
        turns = RedisTurns(redis_client, fallback=turns)
    return PlaceServices(
        geocoder=geocoder
        or NominatimGeocoder(
            settings.geocoder_base_url, settings.geocoder_contact, app_version
        ),
        cache=cache,
        turns=turns,
    )
