"""Buscar un lugar por nombre o por un punto del mapa (A4b, HU-24, D99).

Primero la caché; si no está, se pide turno al tope global (Nominatim acepta
1 consulta por segundo para toda la app) y se pregunta al buscador. Si el
turno tarda más de 2 s, 503: mejor que dejar a la persona esperando.
"""

import re
import time
from collections.abc import Callable
from dataclasses import replace

from app.modules.albums.entities.errors import (
    PlaceNotFoundError,
    PlaceSearchUnavailableError,
)
from app.modules.albums.entities.photo import coordinate
from app.modules.albums.entities.place import Place
from app.modules.albums.use_cases.place_ports import Geocoder, PlaceCache, Turns

MIN_QUERY_LENGTH = 2
MAX_QUERY_LENGTH = 100
MAX_PLACES = 5
MAX_WAIT_SECONDS = 2.0
TURNS_KEY = "geocoder"


def normalize_query(query: str) -> str:
    """Minúsculas y espacios simples: "  Machu   PICCHU" y "machu picchu" son
    la misma búsqueda para la caché."""
    return re.sub(r"\s+", " ", query).strip().casefold()


class _PlaceLookup:
    def __init__(
        self,
        geocoder: Geocoder,
        cache: PlaceCache,
        turns: Turns,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._geocoder = geocoder
        self._cache = cache
        self._turns = turns
        self._sleep = sleep

    def _cached(self, key: str, ask: Callable[[], list[Place]]) -> list[Place]:
        places = self._cache.get(key)
        if places is None:
            self._wait_for_turn()
            places = ask()
            self._cache.put(key, places)
        return places

    def _wait_for_turn(self) -> None:
        waited = 0.0
        while (wait := self._turns.hit(TURNS_KEY)) is not None:
            if waited + wait > MAX_WAIT_SECONDS:
                raise PlaceSearchUnavailableError
            self._sleep(wait)
            waited += wait


class SearchPlaces(_PlaceLookup):
    def execute(self, query: str) -> list[Place]:
        """Hasta 5 lugares. Lo que se busca no se guarda con la cuenta."""
        text = normalize_query(query)
        if not MIN_QUERY_LENGTH <= len(text) <= MAX_QUERY_LENGTH:
            return []
        places = self._cached(f"search:{text}", lambda: self._geocoder.search(text))
        return places[:MAX_PLACES]


class ReversePlace(_PlaceLookup):
    def execute(self, latitude: float, longitude: float) -> Place:
        """El lugar con nombre en ese punto, con las coordenadas que se
        mandaron (P2). Sin nombre: 404 place_not_found."""
        lat, lon = coordinate(latitude, 90), coordinate(longitude, 180)
        # Unos 10 m: tocar casi el mismo punto reusa la respuesta.
        key = f"reverse:{lat:.4f},{lon:.4f}"
        places = self._cached(key, lambda: _as_list(self._geocoder.reverse(lat, lon)))
        if not places:
            raise PlaceNotFoundError
        return replace(places[0], latitude=lat, longitude=lon)


def _as_list(place: Place | None) -> list[Place]:
    return [place] if place else []
