"""Puertos del buscador de lugares (A4b, HU-24, D99 P1)."""

from decimal import Decimal
from typing import Protocol

from app.modules.albums.entities.place import Place


class Geocoder(Protocol):
    """Nominatim u otro servidor compatible. Lanza PlaceSearchUnavailableError
    si no responde, responde con error o no se le entiende."""

    def search(self, query: str) -> list[Place]:
        """Hasta 5 lugares, en español si existe."""
        ...

    def reverse(self, latitude: Decimal, longitude: Decimal) -> Place | None:
        """El lugar con nombre en ese punto; None si no hay ninguno."""
        ...


class PlaceCache(Protocol):
    """Respuestas guardadas 24 h: la misma búsqueda no vuelve a salir (P1)."""

    def get(self, key: str) -> list[Place] | None: ...

    def put(self, key: str, places: list[Place]) -> None: ...


class Turns(Protocol):
    """El tope global de consultas al buscador (1 por segundo, P1).

    Lo cumple el límite de intentos de shared (`RateLimit`).
    """

    def hit(self, key: str) -> float | None:
        """Pide turno. Devuelve los segundos a esperar si no lo hay."""
        ...
