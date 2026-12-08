"""Entidad User: la cuenta y sus estados (RN-11 a RN-14, RN-17, RN-68)."""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import StrEnum

from app.modules.auth.entities.errors import (
    AccountNotActiveError,
    AccountPendingDeletionError,
    AccountSuspendedError,
    CannotSuspendSuperuserError,
    DeletionPeriodOverError,
    EmailNotVerifiedError,
)
from app.shared.entities.ids import new_id

DELETION_GRACE_PERIOD = timedelta(days=30)  # RN-14


class AccountStatus(StrEnum):
    UNVERIFIED = "unverified"
    ACTIVE = "active"
    DEACTIVATED = "deactivated"
    PENDING_DELETION = "pending_deletion"
    SUSPENDED = "suspended"


@dataclass
class User:
    id: uuid.UUID
    username: str
    email: str
    password_hash: str
    first_name: str
    paternal_surname: str
    maternal_surname: str | None
    birth_date: date
    status: AccountStatus
    # Solo lo da el archivo de superusuarios (D28, D90), nunca el registro.
    is_superuser: bool = False
    email_verified_at: datetime | None = None
    deletion_requested_at: datetime | None = None
    suspended_at: datetime | None = None
    # La pone la base al crear la cuenta; cambia con cada contraseña nueva.
    password_changed_at: datetime | None = None
    # La pone la base al crear la cuenta.
    created_at: datetime | None = None

    @classmethod
    def register(
        cls,
        *,
        username: str,
        email: str,
        password_hash: str,
        first_name: str,
        paternal_surname: str,
        maternal_surname: str | None,
        birth_date: date,
    ) -> "User":
        """Toda cuenta nueva empieza sin verificar (RN-12)."""
        return cls(
            id=new_id(),
            username=username,
            email=email,
            password_hash=password_hash,
            first_name=first_name,
            paternal_surname=paternal_surname,
            maternal_surname=maternal_surname,
            birth_date=birth_date,
            status=AccountStatus.UNVERIFIED,
        )

    @classmethod
    def create_superuser(
        cls,
        *,
        username: str,
        email: str,
        password_hash: str,
        first_name: str,
        paternal_surname: str,
        maternal_surname: str | None,
        birth_date: date,
        now: datetime,
    ) -> "User":
        """Cuenta del archivo de superusuarios (D90): activa y ya verificada."""
        user = cls.register(
            username=username,
            email=email,
            password_hash=password_hash,
            first_name=first_name,
            paternal_surname=paternal_surname,
            maternal_surname=maternal_surname,
            birth_date=birth_date,
        )
        user.verify_email(now)
        user.is_superuser = True
        return user

    def promote_to_superuser(self) -> bool:
        """Da el rol (D90). Devuelve False si ya lo tenía."""
        if self.is_superuser:
            return False
        self.is_superuser = True
        return True

    def demote_superuser(self) -> None:
        """Quita el rol: ya no está en el archivo (D90)."""
        self.is_superuser = False

    @property
    def is_active(self) -> bool:
        return self.status is AccountStatus.ACTIVE

    @property
    def is_unverified(self) -> bool:
        return self.status is AccountStatus.UNVERIFIED

    @property
    def has_verified_email(self) -> bool:
        """Una cuenta suspendida puede no haberlo verificado nunca (D92)."""
        return self.email_verified_at is not None

    @property
    def can_recover_password(self) -> bool:
        """Una cuenta suspendida no recibe el enlace: igual no puede entrar (RN-17)."""
        return self.status is not AccountStatus.SUSPENDED

    def verify_email(self, now: datetime) -> bool:
        """Activa la cuenta. Devuelve False si ya estaba verificada (HU-02)."""
        if not self.is_unverified:
            return False
        self.status = AccountStatus.ACTIVE
        self.email_verified_at = now
        return True

    def admit_login(self, now: datetime) -> None:
        """Deja entrar, reactivando si hace falta, o dice por qué no."""
        match self.status:
            case AccountStatus.UNVERIFIED:
                raise EmailNotVerifiedError  # RN-11
            case AccountStatus.SUSPENDED:
                raise AccountSuspendedError  # RN-17
            case AccountStatus.DEACTIVATED:
                self.status = AccountStatus.ACTIVE  # RN-68
            case AccountStatus.PENDING_DELETION:
                self._cancel_deletion(now)
            case AccountStatus.ACTIVE:
                pass

    def deactivate(self) -> None:
        """Desactiva la cuenta (RN-68): vuelve a activa al iniciar sesión."""
        if not self.is_active:
            raise AccountNotActiveError
        self.status = AccountStatus.DEACTIVATED

    def request_deletion(self, now: datetime) -> None:
        """Pide eliminar la cuenta (RN-14): 30 días para arrepentirse."""
        if not self.is_active:
            raise AccountNotActiveError
        self.status = AccountStatus.PENDING_DELETION
        self.deletion_requested_at = now

    def suspend(self, now: datetime) -> bool:
        """Suspende (RN-16, RN-17). Devuelve False si ya estaba suspendida."""
        if self.is_superuser:
            raise CannotSuspendSuperuserError
        if self.status is AccountStatus.SUSPENDED:
            return False
        if self.status is AccountStatus.PENDING_DELETION:
            # La base no admite los dos estados, y la purga la va a borrar.
            raise AccountPendingDeletionError
        self.status = AccountStatus.SUSPENDED
        self.suspended_at = now
        return True

    def lift_suspension(self) -> bool:
        """Vuelve a activa, o a sin verificar si nunca verificó (RN-16).
        Devuelve False si no estaba suspendida."""
        if self.status is not AccountStatus.SUSPENDED:
            return False
        self.status = (
            AccountStatus.ACTIVE if self.email_verified_at else AccountStatus.UNVERIFIED
        )
        self.suspended_at = None
        return True

    def change_username(self, username: str) -> None:
        """Usuario nuevo (RN-09). Que sea único lo impone la base."""
        self.username = username

    def replace_password_hash(self, password_hash: str) -> None:
        """Mismo password con un hash al día (RNF-08): no cuenta como cambio."""
        self.password_hash = password_hash

    def change_password(self, password_hash: str, now: datetime) -> None:
        """Contraseña nueva: invalida los enlaces de recuperación anteriores (RN-19)."""
        self.password_hash = password_hash
        self.password_changed_at = now

    def _cancel_deletion(self, now: datetime) -> None:
        """Entrar dentro de los 30 días cancela la eliminación (RN-14)."""
        requested_at = self.deletion_requested_at
        if requested_at and now - requested_at >= DELETION_GRACE_PERIOD:
            raise DeletionPeriodOverError
        self.status = AccountStatus.ACTIVE
        self.deletion_requested_at = None
