"""Correo que avisa a la persona que su cuenta fue suspendida (RN-16)."""

from app.modules.auth.entities.user import User
from app.shared.use_cases.ports import EmailMessage, EmailSender


class SuspensionMailer:
    def __init__(self, email_sender: EmailSender) -> None:
        # La composición le pasa el enviador diferido (D74): se envía después
        # de responder y un fallo del correo no deshace la suspensión.
        self._email_sender = email_sender

    def send(self, user: User) -> None:
        self._email_sender.send(
            EmailMessage(
                to=user.email,
                subject="Tu cuenta de Memories fue suspendida",
                text=(
                    f"Hola, {user.first_name}:\n\n"
                    "Tu cuenta de Memories fue suspendida. Mientras dure la "
                    "suspensión no podrás iniciar sesión.\n"
                ),
            )
        )
