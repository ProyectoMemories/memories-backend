"""ProfileGateway con SQLAlchemy: lee y edita el perfil en app_user."""

import uuid

from sqlalchemy.orm import Session

from app.modules.users.adapters.gateways.orm_models import ProfileRecord
from app.modules.users.entities.profile import Profile


class SqlProfileGateway:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, user_id: uuid.UUID) -> Profile | None:
        record = self._session.get(ProfileRecord, user_id)
        return _to_entity(record) if record else None

    def get_for_update(self, user_id: uuid.UUID) -> Profile | None:
        # populate_existing: si la fila ya estaba cargada, lee la versión bloqueada.
        record = self._session.get(
            ProfileRecord, user_id, with_for_update=True, populate_existing=True
        )
        return _to_entity(record) if record else None

    def save(self, profile: Profile) -> None:
        record = self._session.get(ProfileRecord, profile.id)
        if record is None:
            raise LookupError(f"No existe el perfil {profile.id}")
        # Solo el nombre y los apellidos: el usuario y el correo son
        # credenciales y los escribe auth (D81, design §5).
        record.first_name = profile.first_name
        record.paternal_surname = profile.paternal_surname
        record.maternal_surname = profile.maternal_surname
        self._session.flush()


def _to_entity(record: ProfileRecord) -> Profile:
    return Profile(
        id=record.id,
        username=record.username,
        email=record.email,
        first_name=record.first_name,
        paternal_surname=record.paternal_surname,
        maternal_surname=record.maternal_surname,
    )
