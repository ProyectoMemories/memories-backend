"""Composición de users: conecta cada puerto con su adaptador.

users todavía no tiene nada que crear una sola vez (hash, tokens): solo arma,
para cada petición, los interactores con gateways y la unidad de trabajo
sobre su sesión de base.
"""

from sqlalchemy.orm import Session

from app.modules.users.adapters.gateways.profile_gateway import SqlProfileGateway
from app.modules.users.use_cases.get_my_profile import GetMyProfile
from app.modules.users.use_cases.update_my_profile import UpdateMyProfile
from app.shared.adapters.sql_unit_of_work import SqlUnitOfWork


class UsersUseCaseFactory:
    """Interactores de una petición. Implementa UsersUseCases (adapters/controllers)."""

    def __init__(self, session: Session) -> None:
        self._profiles = SqlProfileGateway(session)
        self._unit_of_work = SqlUnitOfWork(session)

    def get_my_profile(self) -> GetMyProfile:
        return GetMyProfile(self._profiles)

    def update_my_profile(self) -> UpdateMyProfile:
        return UpdateMyProfile(self._profiles, self._unit_of_work)


class UsersModule:
    def use_cases(self, session: Session) -> UsersUseCaseFactory:
        return UsersUseCaseFactory(session)
