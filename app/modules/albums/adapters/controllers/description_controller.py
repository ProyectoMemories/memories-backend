"""Descripciones del álbum (A5, HU-35 a HU-39, RF-10).

Bajo /api/v1/albums/{album_id}: los textos sueltos en /descriptions y el de una
foto en /photos/{photo_id}/description. Sin acceso al álbum, o un texto o una
foto de otro álbum: 404 (D60); miembro sin permiso: 403 (D93).
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Query, Response, status

from app.modules.albums.adapters.controllers.dependencies import (
    CurrentUser,
    UseCases,
)
from app.modules.albums.adapters.controllers.description_requests import (
    ArrangeTextsRequest,
    DescriptionRequest,
)
from app.modules.albums.adapters.controllers.errors import (
    FORBIDDEN,
    NOT_FOUND,
    UNAUTHORIZED,
)
from app.modules.albums.adapters.presenters.description_cursor import (
    decode_description_cursor,
)
from app.modules.albums.adapters.presenters.description_presenter import (
    present_description,
    present_description_page,
)
from app.modules.albums.adapters.presenters.description_responses import (
    DescriptionPageResponse,
    DescriptionResponse,
)
from app.shared.adapters.error_presenter import ErrorResponse, ValidationErrorResponse

descriptions_router = APIRouter(
    prefix="/api/v1/albums/{album_id}", tags=["descriptions"]
)

_INVALID_TEXT = {
    "model": ValidationErrorResponse | ErrorResponse,
    "description": (
        "invalid_description: vacío, solo espacios o de más de 2000 caracteres (RN-36)"
    ),
}
_INVALID_CURSOR = {
    "model": ErrorResponse,
    "description": "invalid_cursor: el cursor no es uno que haya dado la API",
}
_ORDER_CHANGED = {
    "model": ErrorResponse,
    "description": (
        "text_order_changed: alguien guardó otro orden; pide la primera página"
    ),
}
_ORDER_OUTDATED = {
    "model": ErrorResponse,
    "description": (
        "text_order_outdated: la lista no trae exactamente los textos sueltos del álbum"
    ),
}
_INVALID_ORDER = {
    "model": ValidationErrorResponse | ErrorResponse,
    "description": "Hay un texto repetido (invalid_text_order, RN-94)",
}
_WRITE_ERRORS: dict[int | str, dict[str, Any]] = {
    401: UNAUTHORIZED,
    403: FORBIDDEN,
    404: NOT_FOUND,
    422: _INVALID_TEXT,
}


@descriptions_router.get(
    "/descriptions",
    responses={
        400: _INVALID_CURSOR,
        401: UNAUTHORIZED,
        404: NOT_FOUND,
        409: _ORDER_CHANGED,
    },
)
def list_descriptions(
    album_id: uuid.UUID,
    user: CurrentUser,
    use_cases: UseCases,
    cursor: Annotated[
        str | None,
        Query(max_length=200, description="next_cursor de la página anterior."),
    ] = None,
) -> DescriptionPageResponse:
    """Los textos sueltos en el orden del álbum, de 30 en 30 (HU-36, HU-46,
    RN-94). Los ven todos los miembros (RN-60)."""
    after = decode_description_cursor(cursor)
    page = use_cases.list_descriptions().execute(user.id, album_id, after)
    return present_description_page(page)


@descriptions_router.put(
    "/descriptions/order",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        401: UNAUTHORIZED,
        403: FORBIDDEN,
        404: NOT_FOUND,
        409: _ORDER_OUTDATED,
        422: _INVALID_ORDER,
    },
)
def arrange_texts(
    album_id: uuid.UUID,
    body: ArrangeTextsRequest,
    user: CurrentUser,
    use_cases: UseCases,
) -> Response:
    """Guarda el orden de los textos sueltos (HU-47, RN-94): el dueño y los
    editores. Las páginas pedidas antes dan 409 `text_order_changed`."""
    use_cases.arrange_texts().execute(user.id, album_id, body.description_ids)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@descriptions_router.post(
    "/descriptions", status_code=status.HTTP_201_CREATED, responses=_WRITE_ERRORS
)
def write_description(
    album_id: uuid.UUID,
    body: DescriptionRequest,
    user: CurrentUser,
    use_cases: UseCases,
) -> DescriptionResponse:
    """Escribe un texto suelto; el dueño y los editores (HU-35, RN-54)."""
    view = use_cases.write_description().execute(user.id, album_id, body.text)
    return present_description(view)


@descriptions_router.put("/photos/{photo_id}/description", responses=_WRITE_ERRORS)
def set_photo_description(
    album_id: uuid.UUID,
    photo_id: uuid.UUID,
    body: DescriptionRequest,
    user: CurrentUser,
    use_cases: UseCases,
) -> DescriptionResponse:
    """Pone o reemplaza el texto de la foto; quien la subió o el dueño. El de
    otra persona, solo el dueño (HU-37, RN-91)."""
    view = use_cases.set_photo_description().execute(
        user.id, album_id, photo_id, body.text
    )
    return present_description(view)


@descriptions_router.patch("/descriptions/{description_id}", responses=_WRITE_ERRORS)
def change_description(
    album_id: uuid.UUID,
    description_id: uuid.UUID,
    body: DescriptionRequest,
    user: CurrentUser,
    use_cases: UseCases,
) -> DescriptionResponse:
    """Corrige un texto; solo quien lo escribió (HU-38, RN-90)."""
    view = use_cases.change_description().execute(
        user.id, album_id, description_id, body.text
    )
    return present_description(view)


@descriptions_router.delete(
    "/descriptions/{description_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={401: UNAUTHORIZED, 403: FORBIDDEN, 404: NOT_FOUND},
)
def delete_description(
    album_id: uuid.UUID,
    description_id: uuid.UUID,
    user: CurrentUser,
    use_cases: UseCases,
) -> Response:
    """Borra un texto, suelto o de una foto; su autor o el dueño (HU-39,
    RN-54). Los recuerdos ya generados no cambian (RN-58)."""
    use_cases.delete_description().execute(user.id, album_id, description_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
