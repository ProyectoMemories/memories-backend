"""Correos de las invitaciones y de los miembros (RN-28, D96)."""

import uuid

from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.use_cases.invitation_mailer import InvitationMailer
from app.modules.albums.use_cases.member_ports import Person
from tests.modules.albums.use_cases.conftest import FakeEmailSender


def _person(first_name: str) -> Person:
    return Person(uuid.uuid4(), first_name, "Pérez", "ana", "ana@ejemplo.pe")


def test_un_salto_de_linea_en_el_nombre_no_rompe_el_asunto() -> None:
    sender = FakeEmailSender()
    mailer = InvitationMailer(sender, "http://localhost:3000")

    mailer.invite(
        "eva@ejemplo.pe", "Viaje", _person("Ana\r\nBcc: x"), AlbumRole.EDITOR, "t"
    )
    mailer.accepted(_person("Luis"), _person("Ana\nMaría"), "Viaje")
    mailer.left(_person("Luis"), _person("Eva\rLuz"), "Viaje")

    subjects = [email.subject for email in sender.sent]
    assert subjects == [
        "Ana Bcc: x Pérez te invita a un álbum en Memories",
        "Ana María Pérez aceptó tu invitación",
        "Eva Luz Pérez salió de tu álbum",
    ]
