"""Errores de los endpoints de recuerdos, para la documentación OpenAPI."""

from typing import Any

from app.shared.adapters.error_presenter import ErrorResponse, ValidationErrorResponse


def error_doc(description: str) -> dict[str, Any]:
    return {"model": ErrorResponse, "description": description}


UNAUTHORIZED = error_doc("Sin sesión válida")
NOT_FOUND = error_doc(
    "not_found: el álbum, el recuerdo o la página no existen, no están listos "
    "o no tienes acceso (D60)"
)
FORBIDDEN = error_doc("album_permission_denied: tu rol no lo permite (RN-33)")
STORAGE_DOWN = error_doc("storage_unavailable: el almacenamiento no respondió")
INVALID = {
    "model": ValidationErrorResponse | ErrorResponse,
    "description": (
        "invalid_memory (título, elementos o más de 10 fotos), too_many_memories "
        "(tope de recuerdos, RN-59) o validation_error"
    ),
}
PAGE_FILE = {"content": {"image/jpeg": {}}, "description": "La página en JPEG"}
FILE_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: PAGE_FILE,
    401: UNAUTHORIZED,
    404: NOT_FOUND,
    503: STORAGE_DOWN,
}
