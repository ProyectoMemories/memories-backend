"""Presenta el perfil de quien hace la petición."""

from app.modules.users.adapters.presenters.responses import ProfileResponse
from app.modules.users.entities.profile import Profile


def present_profile(profile: Profile, *, is_superuser: bool) -> ProfileResponse:
    """`is_superuser` viene de CurrentUser: el rol es de auth, no de users."""
    return ProfileResponse(
        id=profile.id,
        username=profile.username,
        email=profile.email,
        first_name=profile.first_name,
        paternal_surname=profile.paternal_surname,
        maternal_surname=profile.maternal_surname,
        is_superuser=is_superuser,
    )
