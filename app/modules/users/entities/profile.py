"""Entidad Profile: los datos con que una persona se reconoce en la app (RF-04).

No lleva la fecha de nacimiento, la contraseña ni el estado de la cuenta: la
app no los necesita para mostrar quién inició sesión (privacidad por defecto).
"""

import uuid
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Profile:
    id: uuid.UUID
    username: str
    email: str
    first_name: str
    paternal_surname: str
    maternal_surname: str | None

    def rename(
        self, *, first_name: str, paternal_surname: str, maternal_surname: str | None
    ) -> "Profile":
        """Copia con el nombre y los apellidos nuevos (RF-04, U2).

        El usuario y el correo no cambian aquí: son credenciales y los escribe
        auth (D81, D83).
        """
        return replace(
            self,
            first_name=first_name,
            paternal_surname=paternal_surname,
            maternal_surname=maternal_surname,
        )
