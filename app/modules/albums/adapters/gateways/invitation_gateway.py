"""InvitationGateway con SQLAlchemy sobre album_invitation (A3; RN-28, RN-77).

En la base solo está el hash del token (uq_album_invitation_token).
"""

import uuid
from datetime import datetime

from sqlalchemy import ColumnElement, Select, select, update
from sqlalchemy.orm import Session

from app.modules.albums.adapters.gateways.orm_models import (
    AlbumInvitationRecord,
    AlbumRecord,
    MemberRole,
)
from app.modules.albums.entities.album import AlbumRole
from app.modules.albums.entities.invitation import Invitation
from app.modules.albums.use_cases.member_ports import FoundInvitation


class SqlInvitationGateway:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, invitation: Invitation, token_hash: str) -> None:
        record = AlbumInvitationRecord(
            id=invitation.id,
            album_id=invitation.album_id,
            invited_email=invitation.email,
            role=MemberRole(invitation.role.value),
            token_hash=token_hash,
            invited_by=invitation.invited_by,
            created_at=invitation.created_at,
            expires_at=invitation.expires_at,
        )
        self._session.add(record)
        self._session.flush()

    def get(self, album_id: uuid.UUID, invitation_id: uuid.UUID) -> Invitation | None:
        record = self._session.scalars(
            select(AlbumInvitationRecord).where(
                AlbumInvitationRecord.id == invitation_id,
                AlbumInvitationRecord.album_id == album_id,
            )
        ).one_or_none()
        return _to_entity(record) if record else None

    def pending_of(self, album_id: uuid.UUID, now: datetime) -> list[Invitation]:
        # Por id (UUIDv7): de la más nueva a la más antigua.
        query = _pending(album_id, now).order_by(AlbumInvitationRecord.id.desc())
        return [_to_entity(record) for record in self._session.scalars(query)]

    def revoke_pending_to(self, album_id: uuid.UUID, email: str, now: datetime) -> None:
        # Las condiciones van en el WHERE del UPDATE y no en una subconsulta:
        # si a la vez se acepta esa invitación, PostgreSQL vuelve a revisar la
        # fila ya usada y la deja fuera (ck_album_invitation_used_or_revoked).
        self._session.execute(
            update(AlbumInvitationRecord)
            .where(
                *_pending_conditions(album_id, now),
                AlbumInvitationRecord.invited_email == email,
            )
            .values(revoked_at=now)
            .execution_options(synchronize_session=False)
        )

    def revoke(self, invitation_id: uuid.UUID, now: datetime) -> None:
        self._session.execute(
            update(AlbumInvitationRecord)
            .where(
                AlbumInvitationRecord.id == invitation_id,
                AlbumInvitationRecord.used_at.is_(None),
                AlbumInvitationRecord.revoked_at.is_(None),
            )
            .values(revoked_at=now)
            .execution_options(synchronize_session=False)
        )

    def find_by_token_hash(
        self, token_hash: str, *, for_update: bool = False
    ) -> FoundInvitation | None:
        query = (
            select(AlbumInvitationRecord, AlbumRecord.name, AlbumRecord.owner_id)
            .join(AlbumRecord, AlbumRecord.id == AlbumInvitationRecord.album_id)
            .where(AlbumInvitationRecord.token_hash == token_hash)
        )
        if for_update:
            # Solo la invitación: el álbum no cambia al aceptar.
            query = query.with_for_update(of=AlbumInvitationRecord).execution_options(
                populate_existing=True
            )
        row = self._session.execute(query).one_or_none()
        if row is None:
            return None
        record, album_name, owner_id = row
        return FoundInvitation(_to_entity(record), album_name, owner_id)

    def mark_used(self, invitation: Invitation) -> None:
        self._session.execute(
            update(AlbumInvitationRecord)
            .where(AlbumInvitationRecord.id == invitation.id)
            .values(used_at=invitation.used_at, used_by=invitation.used_by)
            .execution_options(synchronize_session=False)
        )


def _pending_conditions(
    album_id: uuid.UUID, now: datetime
) -> list[ColumnElement[bool]]:
    return [
        AlbumInvitationRecord.album_id == album_id,
        AlbumInvitationRecord.used_at.is_(None),
        AlbumInvitationRecord.revoked_at.is_(None),
        AlbumInvitationRecord.expires_at > now,
    ]


def _pending(album_id: uuid.UUID, now: datetime) -> Select[AlbumInvitationRecord]:
    return select(AlbumInvitationRecord).where(*_pending_conditions(album_id, now))


def _to_entity(record: AlbumInvitationRecord) -> Invitation:
    return Invitation(
        id=record.id,
        album_id=record.album_id,
        email=record.invited_email,
        role=AlbumRole(MemberRole(record.role).value),
        invited_by=record.invited_by,
        created_at=record.created_at,
        expires_at=record.expires_at,
        used_at=record.used_at,
        used_by=record.used_by,
        revoked_at=record.revoked_at,
    )
