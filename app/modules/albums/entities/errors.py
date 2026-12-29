"""Errores de negocio de albums. La categoría da el código HTTP (error_presenter)."""

from app.shared.entities.errors import (
    BusinessRuleError,
    ConflictError,
    ForbiddenError,
    InvalidRequestError,
    NotFoundError,
    PayloadTooLargeError,
    ServiceUnavailableError,
    TooManyRequestsError,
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


class InvalidTagError(BusinessRuleError):
    # RN-41: hasta 50 letras (con tildes y ñ), números o guion bajo.
    code = "invalid_tag"
    message = (
        "La etiqueta debe tener de 1 a 50 letras, números o guion bajo, sin espacios."
    )


class TooManyTagsError(BusinessRuleError):
    # RN-75: hasta 10 etiquetas por álbum (D95).
    code = "too_many_tags"
    message = "Un álbum puede tener hasta 10 etiquetas."


class AlreadyMemberError(ConflictError):
    code = "already_member"
    message = "Esa persona ya es miembro del álbum."


class CannotInviteYourselfError(BusinessRuleError):
    code = "cannot_invite_yourself"
    message = "No puedes invitarte a tu propio álbum."


class AlbumFullError(BusinessRuleError):
    # RN-80: dueño, miembros e invitaciones pendientes (D96).
    code = "album_full"
    message = "Un álbum puede tener hasta 10 personas."


class InvitationNotFoundError(NotFoundError):
    # Igual si no existe, ya se usó o se anuló: no revela cuál (D60).
    code = "invitation_not_found"
    message = "Esta invitación ya no sirve."


class InvitationExpiredError(InvalidRequestError):
    # Como expired_token de auth: el enlace existe pero venció (RN-28).
    code = "invitation_expired"
    message = "Esta invitación venció. Pídele al dueño que te invite otra vez."


class InvitationForAnotherAccountError(ForbiddenError):
    # RN-76: solo la acepta la cuenta del correo invitado.
    code = "invitation_for_another_account"
    message = "Esta invitación es para otro correo."


class OwnerRoleFixedError(BusinessRuleError):
    # RN-03: cada álbum tiene un solo dueño, quien lo creó.
    code = "owner_role_fixed"
    message = "El dueño siempre es dueño del álbum."


class OwnerCannotLeaveError(BusinessRuleError):
    # RN-70: el dueño no sale de su álbum; puede borrarlo.
    code = "owner_cannot_leave"
    message = "El dueño no puede salir de su álbum; puede borrarlo."


class MemberNotFoundError(NotFoundError):
    code = "member_not_found"
    message = "Esa persona no es miembro del álbum."


class PhotoNotFoundError(NotFoundError):
    # Igual si no existe o es de otro álbum (D60).
    code = "not_found"
    message = "No encontramos esa foto."


class DescriptionNotFoundError(NotFoundError):
    # Igual si no existe o es de otro álbum (D60).
    code = "not_found"
    message = "No encontramos ese texto."


class InvalidDescriptionError(BusinessRuleError):
    # RN-36, D39: de 1 a 2000 caracteres, sin contar los espacios de los bordes.
    code = "invalid_description"
    message = "Escribe un texto de hasta 2000 caracteres."


class UnsupportedPhotoTypeError(BusinessRuleError):
    # RN-37, RN-39: se revisa el contenido, no lo que dice el archivo.
    code = "unsupported_photo_type"
    message = "Sube una foto JPEG, PNG o WebP."


class PhotoTooLargeError(PayloadTooLargeError):
    # RN-38, RN-39: 5 MB en el servidor.
    code = "photo_too_large"
    message = "La foto pesa más de 5 MB."


class InvalidPhotoDateError(BusinessRuleError):
    # RN-55: mes y año obligatorios, día opcional; nunca en el futuro.
    code = "invalid_photo_date"
    message = "Elige una fecha válida que no esté en el futuro."


class InvalidPhotoOrderError(BusinessRuleError):
    # RN-88: cada foto va una sola vez en el orden.
    code = "invalid_photo_order"
    message = "Hay una foto repetida en el orden."


class PhotoOrderOutdatedError(ConflictError):
    # RN-88: se subió o se borró una foto mientras alguien ordenaba.
    code = "photo_order_outdated"
    message = "Las fotos del álbum cambiaron mientras ordenabas. Vuelve a intentarlo."


class PhotoOrderChangedError(ConflictError):
    # D104: alguien guardó otro orden después de esa página (otra order_version);
    # la app vuelve a la primera página.
    code = "photo_order_changed"
    message = "El orden del álbum cambió. Vuelve a cargar las fotos."


class InvalidTextOrderError(BusinessRuleError):
    # RN-94: cada texto suelto va una sola vez en el orden.
    code = "invalid_text_order"
    message = "Hay un texto repetido en el orden."


class TextOrderOutdatedError(ConflictError):
    # RN-94: se escribió o se borró un texto suelto mientras alguien ordenaba.
    code = "text_order_outdated"
    message = "Los textos del álbum cambiaron mientras ordenabas. Vuelve a intentarlo."


class TextOrderChangedError(ConflictError):
    # Pt3 de A5b: alguien guardó otro orden de los textos después de esa
    # página; la app vuelve a la primera.
    code = "text_order_changed"
    message = "El orden de los textos cambió. Vuelve a cargarlos."


class InvalidLocationError(BusinessRuleError):
    # RN-84: nombre (1 a 150), latitud y longitud, los tres o ninguno.
    code = "invalid_location"
    message = "Elige un lugar de la lista o marca el punto en el mapa."


class PlaceNotFoundError(NotFoundError):
    # HU-24 (P2): en ese punto del mapa no hay nada con nombre.
    code = "place_not_found"
    message = "No encontramos un lugar con nombre en ese punto. Prueba con otro."


class PlaceSearchUnavailableError(ServiceUnavailableError):
    # HU-24: el buscador no respondió, está ocupado o no está configurado.
    code = "place_search_unavailable"
    message = (
        "No pudimos buscar lugares ahora. Intenta de nuevo o marca el punto en el mapa."
    )


class TooManyPlaceSearchesError(TooManyRequestsError):
    # HU-24 (P1): 10 búsquedas por minuto por cuenta.
    code = "too_many_place_searches"
    message = "Espera un momento antes de buscar otra vez."


class CoverNotFoundError(NotFoundError):
    code = "not_found"
    message = "Este álbum no tiene portada."


class InvalidCursorError(InvalidRequestError):
    """El cursor de la página no es uno que haya dado la API."""

    code = "invalid_cursor"
    message = "No pudimos seguir la lista. Vuelve a cargarla."
