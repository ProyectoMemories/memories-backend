"""InvitationTokens: secreto aleatorio y su SHA-256 (D96, como las sesiones de
RN-67). En la base solo queda el hash."""

import hashlib
import secrets


class SecretInvitationTokens:
    def new(self) -> tuple[str, str]:
        token = secrets.token_urlsafe(32)
        return token, self.hash(token)

    def hash(self, token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()
