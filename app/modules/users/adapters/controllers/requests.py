"""Esquemas de entrada de users: validan el formato antes del interactor."""

from pydantic import BaseModel, ConfigDict, field_validator
from pydantic_core import PydanticCustomError

from app.modules.users.use_cases.update_my_profile import UNCHANGED, ProfileChanges
from app.shared.adapters.request_fields import Name


class UpdateProfileRequest(BaseModel):
    """Lo que no llega no cambia (HU-02).

    Cualquier otro campo se rechaza: así la fecha de nacimiento no se puede
    cambiar (RN-71) y el usuario y el correo no entran por aquí (D83).
    """

    model_config = ConfigDict(extra="forbid")

    first_name: Name | None = None
    paternal_surname: Name | None = None
    maternal_surname: Name | None = None

    @field_validator("first_name", "paternal_surname")
    @classmethod
    def _required_if_sent(cls, value: str | None) -> str | None:
        # Solo corre si el campo llegó: null explícito no vale (RN-07).
        if value is None:
            raise PydanticCustomError("name_required", "No puede quedar vacío.")
        return value

    def to_changes(self) -> ProfileChanges:
        sent = self.model_fields_set
        # El "is not None" de los dos primeros nunca falla (el validador ya
        # rechaza null), pero mypy lo necesita para el tipo.
        return ProfileChanges(
            first_name=(
                self.first_name
                if "first_name" in sent and self.first_name is not None
                else UNCHANGED
            ),
            paternal_surname=(
                self.paternal_surname
                if "paternal_surname" in sent and self.paternal_surname is not None
                else UNCHANGED
            ),
            maternal_surname=(
                self.maternal_surname if "maternal_surname" in sent else UNCHANGED
            ),
        )
