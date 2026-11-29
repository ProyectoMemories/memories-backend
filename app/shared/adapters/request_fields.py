"""Tipos de campo que validan igual en todos los módulos (auth, users)."""

from typing import Annotated

from pydantic import StringConstraints

# Nombre o apellido (RN-07): sin espacios alrededor, de 1 a 100 caracteres.
Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
