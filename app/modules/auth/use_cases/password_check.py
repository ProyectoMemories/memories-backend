"""Revisar la contraseña actual antes de una acción sensible (HU-07, U3)."""

from app.modules.auth.entities.user import User
from app.modules.auth.use_cases.errors import CurrentPasswordIncorrectError
from app.modules.auth.use_cases.ports import PasswordHasher


def ensure_current_password(hasher: PasswordHasher, user: User, password: str) -> None:
    """Lanza CurrentPasswordIncorrectError si `password` no es la de `user`.

    Lo usan "Cambiar contraseña" y "Desactivar mi cuenta" (D87). No rehace el
    hash: si la acción sigue, cada caso de uso guarda lo que corresponda.
    """
    valid, _ = hasher.verify_and_update(password, user.password_hash)
    if not valid:
        raise CurrentPasswordIncorrectError
