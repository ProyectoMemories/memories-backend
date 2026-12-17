"""NominatimGeocoder contra un servidor HTTP falso local (D99 P1).

Las pruebas nunca llaman a Nominatim de verdad: su política lo pide y el CI
no debe depender de un servicio de afuera. Las respuestas siguen el formato
jsonv2 de Nominatim, con `addressdetails`.
"""

import json
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pytest

from app.modules.albums.adapters.services import nominatim_geocoder
from app.modules.albums.adapters.services.nominatim_geocoder import NominatimGeocoder
from app.modules.albums.entities.errors import PlaceSearchUnavailableError
from app.modules.albums.entities.place import Place

MACHU_PICCHU = {
    "place_id": 12345,
    "lat": "-13.1631412",
    "lon": "-72.5449629",
    "category": "tourism",
    "type": "attraction",
    "name": "Machu Picchu",
    "display_name": "Machu Picchu, Aguas Calientes, Urubamba, Cusco, 08681, Perú",
    "address": {
        "tourism": "Machu Picchu",
        "village": "Aguas Calientes",
        "county": "Urubamba",
        "state": "Cusco",
        "postcode": "08681",
        "country": "Perú",
        "country_code": "pe",
    },
}
ROAD_WITHOUT_NAME = {
    "lat": "-12.0464",
    "lon": "-77.0428",
    "name": "",
    "display_name": "125, Jirón de la Unión, Lima, Perú",
    "address": {"house_number": "125", "road": "Jirón de la Unión", "city": "Lima"},
}


@dataclass
class Reply:
    status: int = 200
    body: bytes = b"[]"
    delay: float = 0
    headers: dict[str, str] = field(default_factory=dict)


@dataclass
class FakeNominatim:
    url: str
    reply: Reply = field(default_factory=Reply)
    requests: list[tuple[str, dict[str, list[str]], str]] = field(default_factory=list)

    def answer(self, payload: object, status: int = 200) -> None:
        self.reply = Reply(status, json.dumps(payload).encode())


@pytest.fixture
def server() -> Iterator[FakeNominatim]:
    fake = FakeNominatim(url="")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            agent = self.headers.get("User-Agent", "")
            fake.requests.append((parsed.path, parse_qs(parsed.query), agent))
            time.sleep(fake.reply.delay)
            self.send_response(fake.reply.status)
            self.send_header("Content-Type", "application/json")
            for name, value in fake.reply.headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(fake.reply.body)

        def log_message(self, *args: object) -> None:
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    fake.url = f"http://127.0.0.1:{httpd.server_address[1]}"
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield fake
    httpd.shutdown()
    httpd.server_close()


def _geocoder(
    server: FakeNominatim, contact: str = "equipo@ejemplo.pe"
) -> NominatimGeocoder:
    return NominatimGeocoder(server.url + "/", contact, app_version="0.1.0")


def test_busca_en_espanol_identificandose_y_arma_nombre_y_detalle(
    server: FakeNominatim,
) -> None:
    server.answer([MACHU_PICCHU])

    places = _geocoder(server).search("machu picchu")

    assert places == [
        Place(
            "Machu Picchu",
            "Aguas Calientes, Cusco, Perú",
            Decimal("-13.163141"),  # 6 decimales, como el lugar de una foto
            Decimal("-72.544963"),
        )
    ]
    path, params, agent = server.requests[0]
    assert path == "/search"
    assert params["q"] == ["machu picchu"]
    assert params["accept-language"] == ["es"]
    assert params["limit"] == ["5"]
    assert params["format"] == ["jsonv2"]
    assert agent == "Memories/0.1.0 (equipo@ejemplo.pe)"


def test_sin_nombre_usa_el_primer_tramo_que_no_es_un_numero(
    server: FakeNominatim,
) -> None:
    server.answer([ROAD_WITHOUT_NAME])
    [place] = _geocoder(server).search("jiron de la union")
    assert (place.name, place.detail) == ("Jirón de la Unión", "Lima")


def test_descarta_lo_que_no_trae_coordenadas_o_nombre(server: FakeNominatim) -> None:
    server.answer([{"name": "Sin punto"}, {"lat": "1", "lon": "2"}, MACHU_PICCHU])
    places = _geocoder(server).search("x")
    assert [place.name for place in places] == ["Machu Picchu"]


def test_el_punto_del_mapa_pide_reverse(server: FakeNominatim) -> None:
    server.answer(MACHU_PICCHU)

    place = _geocoder(server).reverse(Decimal("-13.163141"), Decimal("-72.544963"))

    assert place is not None and place.name == "Machu Picchu"
    path, params, _ = server.requests[0]
    assert path == "/reverse"
    assert (params["lat"], params["lon"], params["zoom"]) == (
        ["-13.163141"],
        ["-72.544963"],
        ["18"],
    )


def test_un_punto_sin_nada_es_none(server: FakeNominatim) -> None:
    server.answer({"error": "Unable to geocode"})
    assert _geocoder(server).reverse(Decimal(0), Decimal(-150)) is None


@pytest.mark.parametrize(
    "reply",
    [
        Reply(status=500, body=b"boom"),
        Reply(status=429, body=b"slow down"),
        Reply(body=b"<html>no soy json</html>"),
        Reply(body=b'{"no": "una lista"}'),
    ],
)
def test_un_error_o_algo_que_no_se_entiende_es_503(
    server: FakeNominatim, reply: Reply, caplog: pytest.LogCaptureFixture
) -> None:
    server.reply = reply
    with pytest.raises(PlaceSearchUnavailableError):
        _geocoder(server).search("cusco secreto")
    assert "cusco secreto" not in caplog.text  # la búsqueda no va al registro


def test_si_tarda_demasiado_es_503(
    server: FakeNominatim, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(nominatim_geocoder, "TIMEOUT_SECONDS", 0.2)
    server.reply = Reply(body=b"[]", delay=1)
    with pytest.raises(PlaceSearchUnavailableError):
        _geocoder(server).search("cusco")


def test_si_no_hay_servidor_es_503() -> None:
    geocoder = NominatimGeocoder("http://127.0.0.1:9", "a@b.pe", "0.1.0")
    with pytest.raises(PlaceSearchUnavailableError):
        geocoder.search("cusco")


def test_sin_contacto_no_llama_y_avisa_una_vez(
    server: FakeNominatim, caplog: pytest.LogCaptureFixture
) -> None:
    geocoder = _geocoder(server, contact="  ")
    for _ in range(2):
        with pytest.raises(PlaceSearchUnavailableError):
            geocoder.search("cusco")
    assert server.requests == []
    assert caplog.text.count("GEOCODER_CONTACT") == 1


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://x", "nominatim.org"])
def test_solo_acepta_http(url: str) -> None:
    with pytest.raises(ValueError, match="GEOCODER_BASE_URL"):
        NominatimGeocoder(url, "a@b.pe", "0.1.0")


def test_no_sigue_redirecciones(server: FakeNominatim) -> None:
    server.reply = Reply(status=302, headers={"Location": "ftp://otro/archivo"})
    with pytest.raises(PlaceSearchUnavailableError):
        _geocoder(server).search("cusco")
    assert len(server.requests) == 1


def test_una_respuesta_cortada_es_503(server: FakeNominatim) -> None:
    server.reply = Reply(body=b"[{", headers={"Content-Length": "1000"})
    with pytest.raises(PlaceSearchUnavailableError):
        _geocoder(server).search("cusco")


def test_descarta_coordenadas_fuera_del_mapa(server: FakeNominatim) -> None:
    server.answer(
        [
            {**MACHU_PICCHU, "lat": "1e999"},
            {**MACHU_PICCHU, "lon": "-181"},
            MACHU_PICCHU,
        ]
    )
    [place] = _geocoder(server).search("x")
    assert place.latitude == Decimal("-13.163141")
