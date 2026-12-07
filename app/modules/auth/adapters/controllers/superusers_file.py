"""Lee el archivo local de superusuarios (D90) y lo convierte en entradas.

Cada entrada se valida con las mismas reglas de formato que el registro. Los
motivos de error nunca incluyen lo escrito, para que la contraseña no termine
en el log.
"""

import json
import re
from datetime import date
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, ValidationError

from app.modules.auth.adapters.controllers.requests import Username
from app.modules.auth.use_cases.seed_superusers import SuperuserEntry
from app.shared.adapters.request_fields import Name

# Solo un usuario con forma válida se copia al log; si no, podría ser cualquier
# cosa (hasta una contraseña en el campo equivocado).
_SAFE_USERNAME = re.compile(r"^[A-Za-z0-9._]{1,30}$")


class SuperusersFileError(Exception):
    """El archivo no se puede usar: no es JSON o no es una lista."""


class _FileEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Annotated[EmailStr, Field(max_length=254)]
    username: Username
    password: Annotated[str, Field(max_length=1024)]
    first_name: Name
    paternal_surname: Name
    maternal_surname: Name | None = None
    birth_date: date


def parse_superusers(
    text: str,
) -> tuple[list[SuperuserEntry], list[tuple[str, str]]]:
    """Devuelve las entradas válidas y, para cada inválida, quién es y por qué."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise SuperusersFileError(
            f"no es un JSON válido (línea {error.lineno})"
        ) from error
    if not isinstance(data, list):
        raise SuperusersFileError("debe ser una lista de cuentas: [ {...}, ... ]")
    entries: list[SuperuserEntry] = []
    errors: list[tuple[str, str]] = []
    for number, item in enumerate(data, start=1):
        try:
            entries.append(_to_entry(_FileEntry.model_validate(item)))
        except ValidationError as error:
            errors.append((_label(number, item), _reasons(error)))
    return entries, errors


def _to_entry(entry: _FileEntry) -> SuperuserEntry:
    return SuperuserEntry(
        username=entry.username,
        email=str(entry.email),
        password=entry.password,
        first_name=entry.first_name,
        paternal_surname=entry.paternal_surname,
        maternal_surname=entry.maternal_surname,
        birth_date=entry.birth_date,
    )


def _label(number: int, item: Any) -> str:
    username = item.get("username") if isinstance(item, dict) else None
    shown = isinstance(username, str) and _SAFE_USERNAME.match(username)
    return f"entrada {number}" + (f" ({username})" if shown else "")


def _reasons(error: ValidationError) -> str:
    # include_input=False: el valor escrito (quizá la contraseña) no se copia.
    return "; ".join(
        f"{'.'.join(str(part) for part in detail['loc']) or 'entrada'}: {detail['msg']}"
        for detail in error.errors(include_input=False, include_url=False)
    )
