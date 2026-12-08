"""Controller del superusuario: lista de cuentas y suspensión (HU-07 y HU-08 de
users, U5b; RN-02, RN-16, RN-17, D91).

Quien no es superusuario recibe 404 en todas las rutas (D60, D91).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.modules.auth.adapters.controllers.dependencies import Superuser, UseCases
from app.modules.auth.adapters.presenters.account_presenter import (
    present_account_page,
)
from app.modules.auth.adapters.presenters.responses import AccountPageResponse
from app.modules.auth.entities.user import AccountStatus
from app.modules.auth.use_cases.list_accounts import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    ListAccountsInput,
)
from app.shared.adapters.error_presenter import ErrorResponse

admin_router = APIRouter(prefix="/api/v1/admin/accounts", tags=["admin"])

_UNAUTHORIZED = {"model": ErrorResponse, "description": "Sin sesión válida"}
_NOT_FOUND = {
    "model": ErrorResponse,
    "description": "No eres superusuario o la cuenta no existe",
}


@admin_router.get("", responses={401: _UNAUTHORIZED, 404: _NOT_FOUND})
def list_accounts(
    _: Superuser,
    use_cases: UseCases,
    q: Annotated[
        str | None,
        Query(max_length=254, description="Comienzo del usuario o del correo."),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    cursor: Annotated[
        uuid.UUID | None, Query(description="next_cursor de la página anterior.")
    ] = None,
    status: Annotated[
        AccountStatus | None, Query(description="Solo las cuentas en este estado.")
    ] = None,
    superuser: Annotated[
        bool | None,
        Query(description="true: solo superusuarios; false: solo cuentas normales."),
    ] = None,
) -> AccountPageResponse:
    """Cuentas de la más nueva a la más antigua. Sin datos de álbumes ni fotos."""
    page = use_cases.list_accounts().execute(
        ListAccountsInput(
            search=q,
            limit=limit,
            cursor=cursor,
            status=status,
            is_superuser=superuser,
        )
    )
    return present_account_page(page)


@admin_router.post(
    "/{account_id}/suspend",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        401: _UNAUTHORIZED,
        404: _NOT_FOUND,
        409: {
            "model": ErrorResponse,
            "description": "Es superusuario o está pendiente de eliminación",
        },
    },
)
def suspend_account(
    account_id: uuid.UUID, _: Superuser, use_cases: UseCases
) -> Response:
    """Suspende la cuenta, cierra sus sesiones y le avisa por correo (RN-16, RN-17).

    Si ya estaba suspendida, no hace nada.
    """
    use_cases.suspend_account().execute(account_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@admin_router.post(
    "/{account_id}/unsuspend",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={401: _UNAUTHORIZED, 404: _NOT_FOUND},
)
def lift_suspension(
    account_id: uuid.UUID, _: Superuser, use_cases: UseCases
) -> Response:
    """Levanta la suspensión, sin correo (RN-16).

    Si no estaba suspendida, no hace nada.
    """
    use_cases.lift_suspension().execute(account_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
