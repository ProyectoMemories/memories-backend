"""Presenta la lista de cuentas del superusuario (HU-07 de users, U5b).

Solo datos de la cuenta: nada de álbumes, fotos ni recuerdos (RN-02).
"""

from app.modules.auth.adapters.presenters.responses import (
    AccountPageResponse,
    AccountResponse,
)
from app.modules.auth.entities.user import User
from app.modules.auth.use_cases.list_accounts import AccountPage


def present_account_page(page: AccountPage) -> AccountPageResponse:
    return AccountPageResponse(
        items=[_present_account(user) for user in page.items],
        next_cursor=page.next_cursor,
    )


def _present_account(user: User) -> AccountResponse:
    if user.created_at is None:
        # Solo falta en una cuenta que todavía no se guardó: aquí no puede pasar.
        raise ValueError(f"La cuenta {user.id} no trae created_at")
    return AccountResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        first_name=user.first_name,
        paternal_surname=user.paternal_surname,
        maternal_surname=user.maternal_surname,
        status=user.status,
        is_superuser=user.is_superuser,
        created_at=user.created_at,
    )
