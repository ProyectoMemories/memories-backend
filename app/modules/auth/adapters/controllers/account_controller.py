"""Controller de la cuenta: cambiar el nombre de usuario (HU-03 de users, D83)."""

from fastapi import APIRouter, Depends, Response, status

from app.modules.auth.adapters.controllers.dependencies import CurrentUser, UseCases
from app.modules.auth.adapters.controllers.requests import ChangeUsernameRequest
from app.modules.auth.use_cases.change_username import ChangeUsernameInput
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
