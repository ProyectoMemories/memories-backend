"""Dobles en memoria de los puertos de users."""

import uuid

from app.modules.users.entities.profile import Profile


class InMemoryProfileGateway:
    def __init__(self, *profiles: Profile) -> None:
        self.profiles = {profile.id: profile for profile in profiles}
        self.saved: list[Profile] = []

    def get(self, user_id: uuid.UUID) -> Profile | None:
        return self.profiles.get(user_id)

    def get_for_update(self, user_id: uuid.UUID) -> Profile | None:
        return self.profiles.get(user_id)

    def save(self, profile: Profile) -> None:
        self.saved.append(profile)
        self.profiles[profile.id] = profile


class FakeUnitOfWork:
    def __init__(self) -> None:
        self.commits = 0

    def commit(self) -> None:
        self.commits += 1


def make_profile(username: str, maternal_surname: str | None = None) -> Profile:
    return Profile(
        id=uuid.uuid4(),
        username=username,
        email=f"{username}@correo.com",
        first_name="Ana",
        paternal_surname="Ríos",
        maternal_surname=maternal_surname,
    )
