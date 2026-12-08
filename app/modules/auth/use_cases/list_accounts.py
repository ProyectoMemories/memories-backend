"""Caso de uso: listar las cuentas para el superusuario (HU-07 de users, U5b).

RN-02: solo datos de la cuenta; nada de álbumes, fotos ni recuerdos.
"""

import uuid
from dataclasses import dataclass

from app.modules.auth.entities.user import AccountStatus, User
from app.modules.auth.use_cases.ports import AccountFilter, UserGateway

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


@dataclass(frozen=True)
class ListAccountsInput:
    search: str | None = None
    limit: int = DEFAULT_PAGE_SIZE
    cursor: uuid.UUID | None = None
    status: AccountStatus | None = None
    is_superuser: bool | None = None


@dataclass(frozen=True)
class AccountPage:
    items: list[User]
    next_cursor: uuid.UUID | None


class ListAccounts:
    def __init__(self, users: UserGateway) -> None:
        self._users = users

    def execute(self, data: ListAccountsInput) -> AccountPage:
        limit = min(max(data.limit, 1), MAX_PAGE_SIZE)
        # Una fila de más dice si hay otra página sin contar todas.
        filters = AccountFilter(data.search or None, data.status, data.is_superuser)
        rows = self._users.list_accounts(filters, limit + 1, data.cursor)
        items = rows[:limit]
        has_more = len(rows) > limit
        return AccountPage(items, items[-1].id if has_more else None)
