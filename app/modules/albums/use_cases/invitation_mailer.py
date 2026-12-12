"""Correos de las invitaciones y de los miembros (RN-28, D96).

Se mandan por el EmailSender diferido de la petición: salen después de
responder y, si fallan, no se reintentan (D74).
"""

from urllib.parse import urlencode

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.use_cases.member_ports import Person
from app.shared.use_cases.ports import EmailMessage, EmailSender

_ROLE_TEXT = {AlbumRole.EDITOR: "editor", AlbumRole.VIEWER: "lector"}


def full_name(person: Person) -> str:
    return f"{person.first_name} {person.paternal_surname}"


def _one_line(text: str) -> str:
    # Un salto de línea en un nombre rompería la cabecera Subject del correo.
    return " ".join(text.split())


class InvitationMailer:
    def __init__(self, email_sender: EmailSender, web_app_origin: str) -> None:
        self._email_sender = email_sender
        # El enlace abre la pantalla /invitations de la app web (D65, D80).
        self._web_app_origin = web_app_origin

    def invite(
        self, to: str, album_name: str, inviter: Person, role: AlbumRole, token: str
    ) -> None:
        link = f"{self._web_app_origin}/invitations?{urlencode({'token': token})}"
        self._email_sender.send(
            EmailMessage(
                to=to,
                subject=_one_line(
                    f"{full_name(inviter)} te invita a un álbum en Memories"
                ),
                text=(
                    f"Hola:\n\n{full_name(inviter)} (@{inviter.username}) te "
                    f'invita al álbum "{album_name}" como {_ROLE_TEXT[role]}.\n\n'
                    f"Para verlo y aceptar, abre este enlace:\n\n{link}\n\n"
                    "Necesitas una cuenta de Memories con este correo; si no la "
                    "tienes, puedes crearla. La invitación vence en 24 horas. Si "
                    "no conoces a esta persona, ignora este correo.\n"
                ),
            )
        )

    def accepted(self, owner: Person, member: Person, album_name: str) -> None:
        self._email_sender.send(
            EmailMessage(
                to=owner.email,
                subject=_one_line(f"{full_name(member)} aceptó tu invitación"),
                text=(
                    f"Hola, {owner.first_name}:\n\n{full_name(member)} "
                    f"(@{member.username}) aceptó tu invitación al álbum "
                    f'"{album_name}".\n'
                ),
            )
        )

    def left(self, owner: Person, member: Person, album_name: str) -> None:
        """D96 (P8): avisa al dueño que alguien salió de su álbum."""
        self._email_sender.send(
            EmailMessage(
                to=owner.email,
                subject=_one_line(f"{full_name(member)} salió de tu álbum"),
                text=(
                    f"Hola, {owner.first_name}:\n\n{full_name(member)} "
                    f'(@{member.username}) salió del álbum "{album_name}". '
                    "Lo que subió se queda en el álbum.\n"
                ),
            )
        )
