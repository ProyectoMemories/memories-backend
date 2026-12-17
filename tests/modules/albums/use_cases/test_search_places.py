"""Buscar lugares con caché y tope global (A4b, HU-24, D99 P1 y P2).

Dobles: un buscador que cuenta las llamadas, una caché en memoria y un tope
que da o niega turno.
"""

from decimal import Decimal

import pytest

from app.modules.albums.entities.errors import (
    PlaceNotFoundError,
    PlaceSearchUnavailableError,
)
from app.modules.albums.entities.place import Place
from app.modules.albums.use_cases.search_places import (
    ReversePlace,
    SearchPlaces,
    normalize_query,
)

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

    def search(self, query: str) -> list[Place]:
        self._check()
        self.searches.append(query)
        return self.places

    def reverse(self, latitude: Decimal, longitude: Decimal) -> Place | None:
        self._check()
        self.reverses += 1
        return self.places[0] if self.places else None

    def _check(self) -> None:
        if self.failing:
            raise PlaceSearchUnavailableError


class FakeCache:
    def __init__(self) -> None:
        self.saved: dict[str, list[Place]] = {}

    def get(self, key: str) -> list[Place] | None:
        return self.saved.get(key)

    def put(self, key: str, places: list[Place]) -> None:
        self.saved[key] = places


class FakeTurns:
    """Devuelve las esperas de la lista, una por pedido; luego siempre turno."""

    def __init__(self, waits: list[float] | None = None) -> None:
        self.waits = list(waits or [])
        self.keys: list[str] = []

    def hit(self, key: str) -> float | None:
        self.keys.append(key)
        return self.waits.pop(0) if self.waits else None


class Kit:
    def __init__(self, waits: list[float] | None = None) -> None:
        self.geocoder = FakeGeocoder()
        self.cache = FakeCache()
        self.turns = FakeTurns(waits)
        self.slept: list[float] = []
        parts = (self.geocoder, self.cache, self.turns, self.slept.append)
        self.search = SearchPlaces(*parts)
        self.reverse = ReversePlace(*parts)


def test_normaliza_mayusculas_y_espacios() -> None:
    assert normalize_query("  Machu   PICCHU\t") == "machu picchu"


def test_la_segunda_busqueda_igual_sale_de_la_cache() -> None:
    kit = Kit()

    first = kit.search.execute("Machu Picchu")
    second = kit.search.execute("  machu  picchu ")

    assert first == second == [MACHU]
    assert kit.geocoder.searches == ["machu picchu"]
    assert kit.turns.keys == ["geocoder"]  # solo la primera pidió turno


def test_devuelve_hasta_5() -> None:
    kit = Kit()
    kit.geocoder.places = [MACHU] * 8
    assert len(kit.search.execute("lima")) == 5


@pytest.mark.parametrize("query", ["", " a ", "x" * 101])
def test_una_busqueda_muy_corta_o_larga_no_pregunta(query: str) -> None:
    kit = Kit()
    assert kit.search.execute(query) == []
    assert kit.geocoder.searches == []


def test_espera_su_turno_si_es_poco() -> None:
    kit = Kit(waits=[1.0])
    assert kit.search.execute("cusco") == [MACHU]
    assert kit.slept == [1.0]


def test_si_el_turno_tarda_mas_de_2_s_es_503_sin_preguntar() -> None:
    kit = Kit(waits=[1.0, 1.5])
    with pytest.raises(PlaceSearchUnavailableError):
        kit.search.execute("cusco")
    assert kit.slept == [1.0]
    assert kit.geocoder.searches == []


def test_si_el_buscador_falla_es_503_y_no_guarda_nada() -> None:
    kit = Kit()
    kit.geocoder.failing = True
    with pytest.raises(PlaceSearchUnavailableError):
        kit.search.execute("cusco")
    assert kit.cache.saved == {}


def test_tambien_guarda_que_no_hubo_resultados() -> None:
    kit = Kit()
    kit.geocoder.places = []
    assert kit.search.execute("zzzz") == []
    assert kit.search.execute("zzzz") == []
    assert len(kit.geocoder.searches) == 1


# ─── Tocar el mapa (P2) ────────────────────────────────────────────────────


def test_el_punto_trae_nombre_y_las_coordenadas_que_se_mandaron() -> None:
    kit = Kit()
    place = kit.reverse.execute(-13.16314149, -72.5458)
    assert (place.name, place.detail) == (MACHU.name, MACHU.detail)
    assert (place.latitude, place.longitude) == (
        Decimal("-13.163141"),
        Decimal("-72.545800"),
    )


def test_casi_el_mismo_punto_sale_de_la_cache() -> None:
    kit = Kit()
    kit.reverse.execute(-13.16311, -72.54581)
    kit.reverse.execute(-13.16313, -72.54583)
    assert kit.geocoder.reverses == 1


def test_un_punto_sin_nombre_es_404_y_se_recuerda() -> None:
    kit = Kit()
    kit.geocoder.places = []
    for _ in range(2):
        with pytest.raises(PlaceNotFoundError):
            kit.reverse.execute(-20.0, -100.0)
    assert kit.geocoder.reverses == 1
