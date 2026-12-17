"""Buscador de lugares, bajo /api/v1/places (A4b, HU-24, D99 P1 y P2).

La API le pregunta a Nominatim: el teléfono no habla con el buscador. Cada
cuenta puede buscar 10 veces por minuto; lo que busca no se guarda con su
cuenta. Endpoints `def`: urllib es síncrono y la espera del turno también.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Query, Request
from pydantic import StringConstraints

from app.modules.albums.adapters.controllers.dependencies import (
    CurrentUser,
    UseCases,
)
from app.modules.albums.adapters.controllers.errors import UNAUTHORIZED
from app.modules.albums.adapters.presenters.place_responses import (
    PlaceListResponse,
    PlaceResponse,
    present_place,
    present_places,
)
from app.modules.albums.entities.errors import TooManyPlaceSearchesError
from app.shared.adapters.error_presenter import ErrorResponse
from app.shared.adapters.rate_limit import check_rate_limit

places_router = APIRouter(prefix="/api/v1/places", tags=["places"])

_TOO_MANY: dict[str, Any] = {
    "model": ErrorResponse,
    "description": "too_many_place_searches: más de 10 por minuto (D99)",
}
_UNAVAILABLE: dict[str, Any] = {
    "model": ErrorResponse,
    "description": "place_search_unavailable: el buscador no respondió o está ocupado",
}
_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: UNAUTHORIZED,
    429: _TOO_MANY,
    503: _UNAVAILABLE,
}


def _count_search(request: Request, user: CurrentUser) -> None:
    check_rate_limit(
        request.app.state.place_search_rate_limiter,
        f"place_search:{user.id}",
        TooManyPlaceSearchesError,
    )


@places_router.get("", responses=_RESPONSES)
def search_places(
    request: Request,
    user: CurrentUser,
    use_cases: UseCases,
    q: Annotated[
        str,
        # 2 a 100 caracteres sin contar los espacios de los bordes (§12.2).
        StringConstraints(strip_whitespace=True, min_length=2, max_length=100),
        Query(examples=["Machu Picchu"]),
    ],
) -> PlaceListResponse:
    """Hasta 5 lugares de OpenStreetMap, en español si existe. Se busca al
    tocar "Buscar", no letra por letra (política de Nominatim)."""
    _count_search(request, user)
    return present_places(use_cases.search_places().execute(q))


@places_router.get(
    "/reverse",
    responses={
        **_RESPONSES,
        404: {
            "model": ErrorResponse,
            "description": "place_not_found: en ese punto no hay nada con nombre",
        },
    },
)
def reverse_place(
    request: Request,
    user: CurrentUser,
    use_cases: UseCases,
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
) -> PlaceResponse:
    """El lugar del punto que se tocó en el mapa, con esas mismas coordenadas
    (P2)."""
    _count_search(request, user)
    return present_place(use_cases.reverse_place().execute(lat, lon))
