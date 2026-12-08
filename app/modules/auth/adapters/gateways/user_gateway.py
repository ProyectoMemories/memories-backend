"""UserGateway con SQLAlchemy: app_user y privacy_consent."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Any, cast

from sqlalchemy import ColumnElement, delete, func, or_, select
from sqlalchemy.engine import CursorResult
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.auth.adapters.gateways import mappers
from app.modules.auth.adapters.gateways.orm_models import UserRecord
from app.modules.auth.entities.errors import EmailTakenError, UsernameTakenError
from app.modules.auth.entities.privacy_consent import PrivacyConsent
from app.modules.auth.entities.user import AccountStatus, User
from app.modules.auth.use_cases.ports import AccountFilter
from app.shared.entities.errors import ConflictError

_UNIQUE_VIOLATION = "23505"
_CONFLICT_BY_CONSTRAINT: dict[str, type[ConflictError]] = {
    "uq_app_user_username_ci": UsernameTakenError,
    "uq_app_user_email_ci": EmailTakenError,
}


class SqlUserGateway:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, user_id: uuid.UUID) -> User | None:
        record = self._session.get(UserRecord, user_id)
        return mappers.user_to_entity(record) if record else None

    def get_for_update(self, user_id: uuid.UUID) -> User | None:
        # populate_existing: Authenticate ya cargó la fila en esta sesión; sin
        # esto, el bloqueo se toma pero se devuelven los valores de antes.
        record = self._session.get(
            UserRecord, user_id, with_for_update=True, populate_existing=True
        )
        return mappers.user_to_entity(record) if record else None

    def get_by_email(self, email: str) -> User | None:
        # lower() usa el índice uq_app_user_email_ci (RN-09).
        return self._one(func.lower(UserRecord.email) == email.lower())

    def get_by_login(self, identifier: str) -> User | None:
        value = identifier.lower()
        # Un correo lleva "@" y un nombre de usuario no: hay a lo sumo uno.
        return self._one(
            or_(
                func.lower(UserRecord.email) == value,
                func.lower(UserRecord.username) == value,
            )
        )

    def add(self, user: User, consent: PrivacyConsent) -> None:
        with self._conflicts_as_business_errors():
            self._session.add(mappers.new_user_record(user))
            # Sin este flush, el ORM podría insertar el consentimiento primero.
            self._session.flush()
            self._session.add(mappers.new_consent_record(consent))
            self._session.flush()

    def save(self, user: User) -> None:
        record = self._session.get(UserRecord, user.id)
        if record is None:
            raise LookupError(f"No existe el usuario {user.id}")
        mappers.copy_user_changes(user, record)
        # El usuario puede cambiar (D83): el choque se detecta aquí y no al
        # confirmar, para responder username_taken.
        with self._conflicts_as_business_errors():
            self._session.flush()

    def list_accounts(
        self, filters: AccountFilter, limit: int, before: uuid.UUID | None
    ) -> list[User]:
        # Por id y no con OFFSET: una cuenta nueva no corre las páginas.
        query = select(UserRecord).order_by(UserRecord.id.desc()).limit(limit)
        if before is not None:
            query = query.where(UserRecord.id < before)
        if filters.status is not None:
            query = query.where(UserRecord.status == filters.status)
        if filters.is_superuser is not None:
            query = query.where(UserRecord.is_superuser.is_(filters.is_superuser))
        if filters.search:
            prefix = _escape_like(filters.search.lower()) + "%"
            query = query.where(
                or_(
                    func.lower(UserRecord.username).like(prefix, escape="\\"),
                    func.lower(UserRecord.email).like(prefix, escape="\\"),
                )
            )
        return [mappers.user_to_entity(r) for r in self._session.scalars(query)]

    def list_superusers(self) -> list[User]:
        records = self._session.scalars(
            select(UserRecord).where(UserRecord.is_superuser.is_(True))
        )
        return [mappers.user_to_entity(record) for record in records]

    def delete_pending_deletion_before(self, cutoff: datetime) -> int:
        # Un solo DELETE que usa el índice ix_app_user_pending_deletion; las
        # claves foráneas de la 0001 borran o desligan lo demás.
        result = self._session.execute(
            delete(UserRecord)
            .where(
                UserRecord.status == AccountStatus.PENDING_DELETION,
                UserRecord.deletion_requested_at <= cutoff,
            )
            .execution_options(synchronize_session=False)
        )
        # Un DELETE devuelve un CursorResult, que es el que trae rowcount.
        return cast(CursorResult[Any], result).rowcount

    @contextmanager
    def _conflicts_as_business_errors(self) -> Iterator[None]:
        try:
            yield
        except IntegrityError as error:
            # Tras un flush fallido SQLAlchemy exige el rollback, y descarta todo
            # lo pendiente de la petición: el caso de uso no debe escribir otra
            # cosa antes de add() o save().
            self._session.rollback()
            conflict = _conflict_for(error)
            if conflict is None:
                raise
            raise conflict from error

    def _one(self, condition: ColumnElement[bool]) -> User | None:
        record = self._session.scalars(
            select(UserRecord).where(condition)
        ).one_or_none()
        return mappers.user_to_entity(record) if record else None


def _escape_like(text: str) -> str:
    """Un "%" o "_" escrito en la búsqueda se busca tal cual."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _conflict_for(error: IntegrityError) -> ConflictError | None:
    """El error de negocio de la restricción única violada, si es una conocida."""
    if getattr(error.orig, "sqlstate", None) != _UNIQUE_VIOLATION:
        return None
    constraint = error.orig.diag.constraint_name  # type: ignore[union-attr]
    conflict = _CONFLICT_BY_CONSTRAINT.get(constraint or "")
    return conflict() if conflict else None
