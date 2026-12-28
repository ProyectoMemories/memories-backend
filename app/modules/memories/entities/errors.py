"""Errores de negocio de memories. La categoría da el código HTTP (error_presenter)."""

from app.shared.entities.errors import (
    BusinessRuleError,
    ForbiddenError,
    InvalidRequestError,
    NotFoundError,
)


class MemoryNotFoundError(NotFoundError):
    # Igual si el álbum o el recuerdo no existen, son ajenos o no están listos
    # (D60).
    code = "not_found"
    message = "No encontramos ese recuerdo."


class MemoryPermissionDeniedError(ForbiddenError):
    # El mismo código que albums: es miembro, pero su rol no lo permite (RN-33).
    code = "album_permission_denied"
    message = "Tu rol en este álbum no permite hacer esto."


class InvalidMemoryError(BusinessRuleError):
    """El título o los elementos incumplen una regla (RN-31, RN-36, RN-56)."""

    code = "invalid_memory"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__()


class TooManyMemoriesError(BusinessRuleError):
    # RN-59: el tope es una constante configurable (MAX_MEMORIES_PER_USER).
    code = "too_many_memories"
    message = "Llegaste al máximo de recuerdos que puedes crear."


class InvalidMemoryCursorError(InvalidRequestError):
    """El cursor de la lista no es uno que haya dado la API: 400, como los de
    fotos y textos."""

    code = "invalid_cursor"
    message = "No pudimos seguir la lista. Vuelve a cargarla."
