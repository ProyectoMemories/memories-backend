"""Geocoder sobre Nominatim (OpenStreetMap) u otro servidor compatible (D99 P1).

Con `urllib` de la librería estándar: son `GET` simples y no hace falta otra
dependencia. Política de Nominatim: identificarse con un contacto real
(`GEOCODER_CONTACT`), 1 consulta por segundo (lo cuida `SearchPlaces`) y no
autocompletar (la app busca al tocar "Buscar").

Los registros nunca llevan lo que la persona buscó ni el punto que tocó.
"""

import http.client
import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from decimal import Decimal, InvalidOperation
from typing import Any

from app.modules.albums.entities.errors import (
    InvalidLocationError,
    PlaceSearchUnavailableError,
)
from app.modules.albums.entities.photo import coordinate
from app.modules.albums.entities.place import Place

TIMEOUT_SECONDS = 5
MAX_RESPONSE_BYTES = 1024 * 1024
LANGUAGE = "es"

# De lo más cercano a lo más amplio; la calle y el código postal nunca (P5).
_LOCALITY = ("city", "town", "village", "hamlet", "municipality", "suburb")
_REGION = ("state", "region", "province", "county")

logger = logging.getLogger(__name__)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Una redirección es un error: así nunca se termina en otro esquema
    (ftp://) u otro servidor que el de GEOCODER_BASE_URL."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


# Sin proxies del entorno (HTTP_PROXY) y sin seguir redirecciones.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


class NominatimGeocoder:
    def __init__(self, base_url: str, contact: str, app_version: str) -> None:
        if not base_url.startswith(("https://", "http://")):
            # urllib también abre file:// y ftp://: solo se acepta HTTP.
            raise ValueError("GEOCODER_BASE_URL debe empezar con https:// o http://")
        self._base_url = base_url.rstrip("/")
        self._contact = contact.strip()
        self._user_agent = f"Memories/{app_version} ({self._contact})"
        self._warned_missing_contact = False

    def search(self, query: str) -> list[Place]:
        items = self._get(
            "search",
            {"q": query, "format": "jsonv2", "addressdetails": 1, "limit": 5},
        )
        if not isinstance(items, list):
            raise self._unreadable("la búsqueda no devolvió una lista")
        return [place for item in items if (place := self._place(item))]

    def reverse(self, latitude: Decimal, longitude: Decimal) -> Place | None:
        item = self._get(
            "reverse",
            {
                "lat": str(latitude),
                "lon": str(longitude),
                "format": "jsonv2",
                "addressdetails": 1,
                "zoom": 18,
            },
        )
        if not isinstance(item, dict):
            raise self._unreadable("el punto no devolvió un objeto")
        if "error" in item:  # "Unable to geocode": en ese punto no hay nada
            return None
        return self._place(item)

    def _get(self, path: str, params: dict[str, str | int]) -> Any:
        if not self._contact:
            if not self._warned_missing_contact:
                self._warned_missing_contact = True
                logger.warning(
                    "Falta GEOCODER_CONTACT: buscar lugares responde 503 (sin "
                    "contacto, Nominatim puede bloquear la API)."
                )
            raise PlaceSearchUnavailableError
        query = urllib.parse.urlencode({**params, "accept-language": LANGUAGE})
        request = urllib.request.Request(  # noqa: S310  # esquema revisado en __init__
            f"{self._base_url}/{path}?{query}",
            headers={"User-Agent": self._user_agent, "Accept": "application/json"},
        )
        try:
            with _OPENER.open(request, timeout=TIMEOUT_SECONDS) as response:
                body = response.read(MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as error:
            raise self._unreadable(f"respondió {error.code} en /{path}") from error
        except (
            urllib.error.URLError,
            TimeoutError,
            OSError,
            http.client.HTTPException,
        ) as error:
            raise self._unreadable(f"no respondió en /{path}: {error}") from error
        if len(body) > MAX_RESPONSE_BYTES:
            raise self._unreadable(f"respuesta de más de 1 MB en /{path}")
        try:
            return json.loads(body)
        except ValueError as error:
            raise self._unreadable(f"respuesta que no es JSON en /{path}") from error

    def _place(self, item: object) -> Place | None:
        if not isinstance(item, dict):
            return None
        name = _name(item)
        try:
            # Con los mismos rangos y 6 decimales que el lugar de una foto.
            latitude = coordinate(Decimal(str(item["lat"])), 90)
            longitude = coordinate(Decimal(str(item["lon"])), 180)
        except (KeyError, InvalidOperation, InvalidLocationError):
            return None
        if not name:
            return None
        return Place(name, _detail(item.get("address"), name), latitude, longitude)

    @staticmethod
    def _unreadable(cause: str) -> PlaceSearchUnavailableError:
        logger.warning("El buscador de lugares falló: %s", cause)
        return PlaceSearchUnavailableError()


def _name(item: dict[str, Any]) -> str:
    """`name` o, si viene vacío, el primer tramo de `display_name` que no sea
    solo un número (como el de una casa)."""
    name = str(item.get("name") or "").strip()
    if name:
        return name
    for part in str(item.get("display_name") or "").split(","):
        part = part.strip()
        if part and not part.replace(" ", "").isdigit():
            return part
    return ""


def _detail(address: object, name: str) -> str:
    """Localidad, región y país, sin repetir el nombre (P5)."""
    if not isinstance(address, dict):
        return ""
    parts: list[str] = []
    for keys in (_LOCALITY, _REGION, ("country",)):
        value = next((str(address[k]) for k in keys if address.get(k)), "")
        if value and value != name and value not in parts:
            parts.append(value)
    return ", ".join(parts)
