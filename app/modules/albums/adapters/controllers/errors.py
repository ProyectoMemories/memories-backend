"""Errores comunes de los endpoints de albums, para la documentación OpenAPI."""

from typing import Any

from app.shared.adapters.error_presenter import ErrorResponse

UNAUTHORIZED: dict[str, Any] = {
    "model": ErrorResponse,
    "description": "Sin sesión válida",
}
NOT_FOUND: dict[str, Any] = {
    "model": ErrorResponse,
    "description": "El álbum (o la foto) no existe o no tienes acceso (D60)",
}
FORBIDDEN: dict[str, Any] = {
    "model": ErrorResponse,
    "description": "Eres miembro, pero tu rol no lo permite (RN-05, D93)",
}
STORAGE_DOWN: dict[str, Any] = {
    "model": ErrorResponse,
    "description": "storage_unavailable: el almacenamiento de fotos no respondió",
}
ONLY_OWNER: dict[str, Any] = {
    "model": ErrorResponse,
    "description": "Eres miembro, pero solo el dueño puede (RN-05, D93)",
}
