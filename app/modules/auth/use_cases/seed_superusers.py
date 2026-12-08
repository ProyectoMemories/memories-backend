"""Caso de uso: crear o actualizar los superusuarios del archivo local (D28, D90).

El archivo manda: cada entrada queda como superusuario y quien ya no está pierde
el rol. Una entrada que no se puede aplicar se salta con el motivo, sin frenar
las demás.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime

from app.modules.auth.entities.age_policy import ensure_minimum_age
from app.modules.auth.entities.password_policy import PasswordPolicy
from app.modules.auth.entities.privacy_consent import PrivacyConsent
from app.modules.auth.entities.user import User
from app.modules.auth.use_cases.ports import PasswordHasher, UserGateway
from app.shared.entities.clock import Clock
from app.shared.entities.errors import AppError
from app.shared.use_cases.ports import UnitOfWork


@dataclass(frozen=True)
class SuperuserEntry:
    username: str
    email: str
    password: str
    first_name: str
    paternal_surname: str
    maternal_surname: str | None
    birth_date: date


@dataclass
class SeedResult:
    """Qué pasó, por nombre de usuario; nunca lleva contraseñas."""

    created: list[str] = field(default_factory=list)
    promoted: list[str] = field(default_factory=list)
    demoted: list[str] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)


class SeedSuperusers:
    def __init__(
        self,
        users: UserGateway,
        unit_of_work: UnitOfWork,
        hasher: PasswordHasher,
        password_policy: PasswordPolicy,
        privacy_policy_version: str,
        clock: Clock,
    ) -> None:
        self._users = users
        self._unit_of_work = unit_of_work
        self._hasher = hasher
        self._password_policy = password_policy
        self._privacy_policy_version = privacy_policy_version
        self._clock = clock

    def execute(
        self, entries: Sequence[SuperuserEntry], *, demote_missing: bool = True
    ) -> SeedResult:
        """Con `demote_missing=False` nadie pierde el rol: se usa cuando el
        archivo trae entradas ilegibles, que podrían ser de alguien que lo tiene."""
        now = self._clock()
        result = SeedResult()
        for entry in entries:
            self._apply(entry, now, result)
        if demote_missing:
            self._demote_missing(entries, result)
        self._unit_of_work.commit()
        return result

    def _demote_missing(
        self, entries: Sequence[SuperuserEntry], result: SeedResult
    ) -> None:
        listed = {entry.email.lower() for entry in entries}
        for user in self._users.list_superusers():
            if user.email.lower() not in listed:
                user.demote_superuser()
                self._users.save(user)
                result.demoted.append(user.username)

    def _apply(self, entry: SuperuserEntry, now: datetime, result: SeedResult) -> None:
        existing = self._users.get_by_email(entry.email)
        if existing is not None and not existing.has_verified_email:
            # Pudo registrarla otra persona con ese correo y su contraseña: con
            # el rol, quedaría superusuario al verificarla. También si está
            # suspendida sin haberlo verificado (D92).
            result.skipped.append((entry.username, "la cuenta existe sin verificar"))
            return
        if existing is not None:
            # Su contraseña y sus datos no se tocan: solo el rol.
            if existing.promote_to_superuser():
                self._users.save(existing)
                result.promoted.append(existing.username)
            return
        # Se revisa antes: un choque en la base desharía todo lo anterior. Un
        # usuario válido no lleva "@", así que esto solo encuentra usuarios.
        if self._users.get_by_login(entry.username) is not None:
            result.skipped.append((entry.username, "el usuario ya es de otra cuenta"))
            return
        try:
            ensure_minimum_age(entry.birth_date, now.date())
            self._password_policy.ensure_acceptable(entry.password)
        except AppError as error:
            result.skipped.append((entry.username, error.message))
            return
        self._create(entry, now)
        result.created.append(entry.username)

    def _create(self, entry: SuperuserEntry, now: datetime) -> None:
        user = User.create_superuser(
            username=entry.username,
            email=entry.email,
            password_hash=self._hasher.hash(entry.password),
            first_name=entry.first_name,
            paternal_surname=entry.paternal_surname,
            maternal_surname=entry.maternal_surname,
            birth_date=entry.birth_date,
            now=now,
        )
        # Como en el registro, queda la versión vigente de la política (RN-50).
        consent = PrivacyConsent.accept(
            user_id=user.id, policy_version=self._privacy_policy_version, now=now
        )
        self._users.add(user, consent)
