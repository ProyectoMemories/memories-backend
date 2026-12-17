"""Doble del buscador de lugares (A4b): nunca se llama a Nominatim en pruebas."""

from collections.abc import Callable
from decimal import Decimal

from app.modules.albums.entities.errors import PlaceSearchUnavailableError
from app.modules.albums.entities.place import Place

MACHU = Place(
    "Machu Picchu",
    "Aguas Calientes, Cusco, Perú",
    Decimal("-13.1631"),
    Decimal("-72.545"),
)


class FakeGeocoder:
    def __init__(self, places: list[Place] | None = None) -> None:
        self.places = places if places is not None else [MACHU]
        self.searches: list[str] = []
        self.reverses = 0
        self.failing = False
        self.on_call: Callable[[], None] | None = None  # se llama en cada consulta

    def search(self, query: str) -> list[Place]:
        self._check()
        self.searches.append(query)
        return self.places

    def reverse(self, latitude: Decimal, longitude: Decimal) -> Place | None:
        self._check()
        self.reverses += 1
        return self.places[0] if self.places else None

    def _check(self) -> None:
        if self.on_call is not None:
            self.on_call()
        if self.failing:
            raise PlaceSearchUnavailableError
