"""Interactores de auth para una petición, sobre su sesión de base de datos."""

from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from app.modules.auth.adapters.gateways.session_gateway import SqlSessionGateway
from app.modules.auth.adapters.gateways.user_gateway import SqlUserGateway
from app.modules.auth.use_cases.authenticate import Authenticate
from app.modules.auth.use_cases.change_password import ChangePassword
from app.modules.auth.use_cases.change_username import ChangeUsername
from app.modules.auth.use_cases.deactivate_account import DeactivateAccount
from app.modules.auth.use_cases.delete_account import DeleteAccount
from app.modules.auth.use_cases.get_privacy_policy import GetPrivacyPolicy
from app.modules.auth.use_cases.lift_suspension import LiftSuspension
from app.modules.auth.use_cases.list_accounts import ListAccounts
from app.modules.auth.use_cases.log_in import LogIn
from app.modules.auth.use_cases.log_out import LogOut
from app.modules.auth.use_cases.password_reset_mailer import PasswordResetMailer
from app.modules.auth.use_cases.refresh_session import RefreshSession
from app.modules.auth.use_cases.register_user import RegisterUser
from app.modules.auth.use_cases.request_password_reset import RequestPasswordReset
from app.modules.auth.use_cases.resend_verification import ResendVerification
from app.modules.auth.use_cases.reset_password import ResetPassword
from app.modules.auth.use_cases.suspend_account import SuspendAccount
from app.modules.auth.use_cases.suspension_mailer import SuspensionMailer
from app.modules.auth.use_cases.verification_mailer import VerificationMailer
from app.modules.auth.use_cases.verify_email import VerifyEmail
from app.shared.adapters.sql_unit_of_work import SqlUnitOfWork
from app.shared.use_cases.ports import EmailSender

if TYPE_CHECKING:
    # Solo para los tipos: composition.py importa este archivo.
    from app.modules.auth.frameworks.composition import AuthModule


class AuthUseCaseFactory:
    """Interactores de una petición. Implementa AuthUseCases (adapters/controllers)."""

    def __init__(
        self, module: "AuthModule", session: Session, deferred_email: EmailSender
    ) -> None:
        self._module = module
        # forgot y resend envían con este, después de responder, para no
        # revelar por el tiempo qué cuentas existen (D74). La suspensión
        # también, para que un correo caído no deshaga la suspensión.
        self._deferred_email = deferred_email
        self._users = SqlUserGateway(session)
        self._sessions = SqlSessionGateway(session)
        self._unit_of_work = SqlUnitOfWork(session)

    def register_user(self) -> RegisterUser:
        module = self._module
        return RegisterUser(
            self._users,
            self._unit_of_work,
            module.hasher,
            module.password_policy,
            module.mailer,
            # La misma versión que entrega GET /legal/privacy-policy (RN-50).
            module.privacy_policy.version,
            module.clock,
        )

    def verify_email(self) -> VerifyEmail:
        module = self._module
        return VerifyEmail(
            self._users, self._unit_of_work, module.email_links, module.clock
        )

    def resend_verification(self) -> ResendVerification:
        module = self._module
        mailer = VerificationMailer(
            self._deferred_email, module.email_links, module.web_app_origin
        )
        return ResendVerification(self._users, mailer, module.clock)

    def log_in(self) -> LogIn:
        module = self._module
        return LogIn(
            self._users,
            self._sessions,
            self._unit_of_work,
            module.hasher,
            module.refresh_secrets,
            module.token_issuer,
            module.clock,
        )

    def refresh_session(self) -> RefreshSession:
        module = self._module
        return RefreshSession(
            self._users,
            self._sessions,
            self._unit_of_work,
            module.refresh_secrets,
            module.token_issuer,
            module.clock,
        )

    def log_out(self) -> LogOut:
        module = self._module
        return LogOut(
            self._sessions, self._unit_of_work, module.refresh_secrets, module.clock
        )

    def authenticate(self) -> Authenticate:
        module = self._module
        return Authenticate(
            self._users, self._sessions, module.access_tokens, module.clock
        )

    def request_password_reset(self) -> RequestPasswordReset:
        module = self._module
        mailer = PasswordResetMailer(
            self._deferred_email, module.reset_tokens, module.web_app_origin
        )
        return RequestPasswordReset(self._users, mailer, module.clock)

    def reset_password(self) -> ResetPassword:
        module = self._module
        return ResetPassword(
            self._users,
            self._sessions,
            self._unit_of_work,
            module.hasher,
            module.password_policy,
            module.reset_tokens,
            module.clock,
        )

    def change_password(self) -> ChangePassword:
        module = self._module
        return ChangePassword(
            self._users,
            self._sessions,
            self._unit_of_work,
            module.hasher,
            module.password_policy,
            module.clock,
        )

    def change_username(self) -> ChangeUsername:
        return ChangeUsername(self._users, self._unit_of_work)

    def deactivate_account(self) -> DeactivateAccount:
        module = self._module
        return DeactivateAccount(
            self._users,
            self._sessions,
            self._unit_of_work,
            module.hasher,
            module.clock,
        )

    def delete_account(self) -> DeleteAccount:
        module = self._module
        return DeleteAccount(
            self._users,
            self._sessions,
            self._unit_of_work,
            module.hasher,
            module.clock,
        )

    def get_privacy_policy(self) -> GetPrivacyPolicy:
        return GetPrivacyPolicy(self._module.privacy_policy)

    def list_accounts(self) -> ListAccounts:
        return ListAccounts(self._users)

    def suspend_account(self) -> SuspendAccount:
        return SuspendAccount(
            self._users,
            self._sessions,
            self._unit_of_work,
            self._module.clock,
            SuspensionMailer(self._deferred_email),
        )

    def lift_suspension(self) -> LiftSuspension:
        return LiftSuspension(self._users, self._unit_of_work)
