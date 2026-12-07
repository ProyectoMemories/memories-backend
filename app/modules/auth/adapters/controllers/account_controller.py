"""Controller de la cuenta: cambiar el usuario (HU-03 de users, D83), desactivar
la cuenta (HU-04, U3, D87) y eliminarla (HU-05, U4, D88)."""

from fastapi import APIRouter, Depends, Response, status

from app.modules.auth.adapters.controllers.dependencies import CurrentUser, UseCases
from app.modules.auth.adapters.controllers.requests import (
    ChangeUsernameRequest,
    CurrentPasswordRequest,
)
from app.modules.auth.adapters.presenters.refresh_cookie import delete_refresh_cookie
from app.modules.auth.use_cases.change_username import ChangeUsernameInput
from app.modules.auth.use_cases.deactivate_account import DeactivateAccountInput
from app.modules.auth.use_cases.delete_account import DeleteAccountInput
from app.shared.adapters.error_presenter import (
    TOO_MANY_ATTEMPTS_RESPONSE,
    ErrorResponse,
)
from app.shared.adapters.rate_limit import limit_by_ip

router = APIRouter()


@router.patch(
    "/username",
    status_code=status.HTTP_204_NO_CONTENT,
    # Sin límite, el 409 serviría para listar qué usuarios existen.
    dependencies=[Depends(limit_by_ip("username_change"))],
    responses={
        401: {"model": ErrorResponse, "description": "Sin sesión"},
        409: {"model": ErrorResponse, "description": "Lo usa otra cuenta"},
        422: {"model": ErrorResponse, "description": "No cumple RN-10"},
        429: TOO_MANY_ATTEMPTS_RESPONSE,
    },
)
def change_username(
    body: ChangeUsernameRequest, user: CurrentUser, use_cases: UseCases
) -> Response:
    """Cambia el usuario de quien inició sesión. La sesión sigue abierta."""
    use_cases.change_username().execute(
        ChangeUsernameInput(user_id=user.id, username=body.username)
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/account/deactivate",
    status_code=status.HTTP_204_NO_CONTENT,
    # Sin límite, serviría para adivinar la contraseña con una sesión robada.
    dependencies=[Depends(limit_by_ip("account_deactivate"))],
    responses={
        401: {"model": ErrorResponse, "description": "Sin sesión"},
        422: {
            "model": ErrorResponse,
            "description": "Contraseña actual incorrecta o vacía",
        },
        429: TOO_MANY_ATTEMPTS_RESPONSE,
    },
)
def deactivate_account(
    body: CurrentPasswordRequest, user: CurrentUser, use_cases: UseCases
) -> Response:
    """Desactiva la cuenta y cierra todas las sesiones, también esta (RN-68).

    Iniciar sesión la reactiva. En web borra la cookie de renovación.
    """
    use_cases.deactivate_account().execute(
        DeactivateAccountInput(user_id=user.id, current_password=body.current_password)
    )
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    delete_refresh_cookie(response)
    return response


@router.post(
    "/account/delete",
    status_code=status.HTTP_204_NO_CONTENT,
    # Sin límite, serviría para adivinar la contraseña con una sesión robada.
    dependencies=[Depends(limit_by_ip("account_delete"))],
    responses={
        401: {"model": ErrorResponse, "description": "Sin sesión"},
        422: {
            "model": ErrorResponse,
            "description": "Contraseña actual incorrecta o vacía",
        },
        429: TOO_MANY_ATTEMPTS_RESPONSE,
    },
)
def delete_account(
    body: CurrentPasswordRequest, user: CurrentUser, use_cases: UseCases
) -> Response:
    """Deja la cuenta pendiente de eliminación y cierra todas las sesiones (RN-14).

    Iniciar sesión dentro de los 30 días la cancela. En web borra la cookie.
    """
    use_cases.delete_account().execute(
        DeleteAccountInput(user_id=user.id, current_password=body.current_password)
    )
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    delete_refresh_cookie(response)
    return response
