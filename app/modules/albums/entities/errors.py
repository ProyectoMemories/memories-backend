"""Errores de negocio de albums. La categoría da el código HTTP (error_presenter)."""

from app.shared.entities.errors import (
    BusinessRuleError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)


class AlbumNameTakenError(ConflictError):
    code = "album_name_taken"
    message = "Ya tienes un álbum con ese nombre."


class AlbumNotFoundError(NotFoundError):
    # Igual para un álbum que no existe y para uno ajeno (D60).
    code = "not_found"
    message = "No encontramos ese álbum."


class AlbumPermissionDeniedError(ForbiddenError):
    # Es miembro, pero su rol no permite la acción (RN-05, D93).
    code = "album_permission_denied"
    message = "Tu rol en este álbum no permite hacer esto."


class InvalidAlbumError(BusinessRuleError):
    """Los datos del álbum incumplen una regla (RN-20 a RN-22, RN-25, RN-36)."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__()
