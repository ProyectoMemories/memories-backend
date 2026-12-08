"""Puertos de auth: lo que los interactores necesitan del exterior.

Los implementan los adaptadores (gateways y services). Los interactores solo
conocen estas interfaces, nunca SQLAlchemy, PyJWT ni pwdlib.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Protocol

from app.modules.auth.entities.privacy_consent import PrivacyConsent
from app.modules.auth.entities.user import AccountStatus, User
from app.modules.auth.entities.user_session import UserSession


class TokenPurpose(StrEnum):
    """Para qué sirve un enlace de correo: uno nunca vale por otro."""

    VERIFY_EMAIL = "verify_email"
    RESET_PASSWORD = "reset_password"  # noqa: S105 (es un propósito, no una clave)


class TokenExpiredError(Exception):
    """El token es auténtico pero ya venció."""


class TokenInvalidError(Exception):
    """El token está alterado, mal formado o no es del tipo esperado."""


@dataclass(frozen=True)
class AccountFilter:
    """Qué cuentas lista el superusuario (HU-07 de users, D92)."""

    # Usuario o correo que empieza con este texto, sin importar mayúsculas.
    search: str | None = None
    status: AccountStatus | None = None
    # True: solo superusuarios; False: solo cuentas normales; None: todas.
    is_superuser: bool | None = None


class UserGateway(Protocol):
    def get(self, user_id: uuid.UUID) -> User | None: ...

    def get_for_update(self, user_id: uuid.UUID) -> User | None:
        """Bloquea la cuenta: dos cambios de contraseña a la vez van de a uno."""
        ...

    def get_by_email(self, email: str) -> User | None: ...

    def get_by_login(self, identifier: str) -> User | None:
        """Por correo o nombre de usuario, sin importar mayúsculas (RN-06)."""
        ...

    def add(self, user: User, consent: PrivacyConsent) -> None:
        """Lanza UsernameTakenError o EmailTakenError si ya existen."""
        ...

    def save(self, user: User) -> None:
        """Lanza UsernameTakenError si el usuario nuevo ya lo usa otra cuenta."""
        ...

    def list_accounts(
        self, filters: AccountFilter, limit: int, before: uuid.UUID | None
    ) -> list[User]:
        """De la más nueva a la más antigua (por id, UUIDv7), hasta `limit`.

        Solo las que cumplen `filters`; `before` sigue después de esa cuenta.
        """
        ...

    def list_superusers(self) -> list[User]:
        """Las cuentas con el rol de superusuario (D90)."""
        ...

    def delete_pending_deletion_before(self, cutoff: datetime) -> int:
        """Borra las cuentas pendientes de eliminación pedida hasta `cutoff`.

        Devuelve cuántas. Lo demás (sesiones, álbumes, autoría) lo resuelve la
        base con sus claves foráneas (RN-14, RN-15).
        """
        ...


class SessionGateway(Protocol):
    def add(self, user_session: UserSession) -> None: ...

    def get(self, session_id: uuid.UUID) -> UserSession | None: ...

    def get_for_update(self, session_id: uuid.UUID) -> UserSession | None:
        """Bloquea la sesión: dos renovaciones con el mismo token van de a una."""
        ...

    def save(self, user_session: UserSession) -> None: ...

    def revoke_all(self, user_id: uuid.UUID, now: datetime) -> None:
        """Cierra todas las sesiones abiertas de la cuenta (RN-67)."""
        ...


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify_and_update(
        self, password: str, password_hash: str
    ) -> tuple[bool, str | None]:
        """Si coincide y, cuando el hash usa parámetros viejos, uno nuevo."""
        ...

    def verify_dummy(self, password: str) -> None:
        """Tarda lo mismo que verificar, para no revelar qué cuentas existen."""
        ...


class AccessTokens(Protocol):
    def create(
        self,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        lifetime: timedelta,
        now: datetime,
    ) -> str: ...

    def read(self, token: str) -> tuple[uuid.UUID, uuid.UUID]:
        """(id de usuario, id de sesión).

        Lanza TokenExpiredError o TokenInvalidError.
        """
        ...


class EmailLinkTokens(Protocol):
    def create(
        self,
        user_id: uuid.UUID,
        purpose: TokenPurpose,
        lifetime: timedelta,
        now: datetime,
    ) -> str: ...

    def read(self, token: str, purpose: TokenPurpose) -> uuid.UUID:
        """Id del usuario. Lanza TokenExpiredError o TokenInvalidError."""
        ...


class PasswordResetTokens(Protocol):
    """Enlace de recuperación ligado a la fecha del último cambio (RN-19)."""

    def create(
        self,
        user_id: uuid.UUID,
        password_changed_at: datetime | None,
        lifetime: timedelta,
        now: datetime,
    ) -> str: ...

    def read(self, token: str) -> tuple[uuid.UUID, datetime | None]:
        """(id de usuario, password_changed_at con que se emitió).

        Lanza TokenExpiredError o TokenInvalidError.
        """
        ...


class RefreshSecrets(Protocol):
    def new_secret(self) -> str: ...

    def hash(self, secret: str) -> str: ...

    def matches(self, secret: str, stored_hash: str) -> bool: ...
