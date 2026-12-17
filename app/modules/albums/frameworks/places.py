"""Lo que necesita el buscador de lugares (A4b, D99 P1), armado una vez al
arrancar la API y compartido por todas las peticiones."""

from dataclasses import dataclass

from app.modules.albums.adapters.services.nominatim_geocoder import NominatimGeocoder
from app.modules.albums.adapters.services.place_cache import (
    InMemoryPlaceCache,
    RedisPlaceCache,
)
from app.modules.albums.use_cases.place_ports import Geocoder, PlaceCache, Turns
from app.shared.adapters.redis_rate_limiter import connect_redis
from app.shared.frameworks.config import Settings


@dataclass(frozen=True)
class PlaceServices:
    geocoder: Geocoder
    cache: PlaceCache
    turns: Turns  # 1 consulta por segundo para toda la API


def build_place_services(
    settings: Settings, turns: Turns, app_version: str, geocoder: Geocoder | None
) -> PlaceServices:
    """Nominatim (o el que diga GEOCODER_BASE_URL) y la caché en Redis si hay
    REDIS_URL; sin Redis, en memoria (D77). `geocoder` lo cambian las pruebas:
    nunca llaman a Nominatim de verdad."""
    in_memory = InMemoryPlaceCache()
    cache: PlaceCache = in_memory
    if settings.redis_url is not None:
        client = connect_redis(settings.redis_url.get_secret_value())
        cache = RedisPlaceCache(client, fallback=in_memory)
    return PlaceServices(
        geocoder=geocoder
        or NominatimGeocoder(
            settings.geocoder_base_url, settings.geocoder_contact, app_version
        ),
        cache=cache,
        turns=turns,
    )
