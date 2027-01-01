"""Doble de las descripciones (A5): la tabla description en memoria."""

import uuid
from collections.abc import Sequence
from dataclasses import replace

from app.modules.albums.entities.description import Description
from app.modules.albums.use_cases.description_ports import (
    DescriptionAuthor,
    DescriptionCursor,
    DescriptionView,
)
from app.modules.albums.use_cases.member_ports import PeopleDirectory


class FakeDescriptionGateway:
    """Cumple DescriptionGateway."""

    def __init__(self, people: PeopleDirectory) -> None:
        self.descriptions: dict[uuid.UUID, Description] = {}
        # El lugar de cada texto suelto (RN-94), como description.position.
        self.positions: dict[uuid.UUID, int] = {}
        self._people = people

    def add(self, description: Description) -> None:
        self.descriptions[description.id] = description
        if description.photo_id is None:
            # Por álbum, como el gateway (max + 1 de ese álbum).
            same_album = [
                position
                for text_id, position in self.positions.items()
                if self.descriptions[text_id].album_id == description.album_id
            ]
            self.positions[description.id] = max(same_album, default=0) + 1

    def find(
        self, album_id: uuid.UUID, description_id: uuid.UUID
    ) -> Description | None:
        found = self.descriptions.get(description_id)
        return found if found and found.album_id == album_id else None

    def of_photo(self, album_id: uuid.UUID, photo_id: uuid.UUID) -> Description | None:
        return next(
            (
                d
                for d in self.descriptions.values()
                if d.photo_id == photo_id and d.album_id == album_id
            ),
            None,
        )

    def view(
        self, album_id: uuid.UUID, description_id: uuid.UUID
    ) -> DescriptionView | None:
        found = self.find(album_id, description_id)
        return self.view_of(found) if found else None

    def list_standalone(
        self, album_id: uuid.UUID, limit: int, after: DescriptionCursor | None
    ) -> list[DescriptionView]:
        items = sorted(
            (
                d
                for d in self.descriptions.values()
                if d.album_id == album_id and d.photo_id is None
            ),
            key=lambda d: self.positions[d.id],
        )
        if after is not None:
            items = [d for d in items if self.positions[d.id] > after.position]
        return [self.view_of(d) for d in items[:limit]]

    def standalone_ids(self, album_id: uuid.UUID) -> list[uuid.UUID]:
        return [
            d.id
            for d in self.descriptions.values()
            if d.album_id == album_id and d.photo_id is None
        ]

    def arrange(
        self, album_id: uuid.UUID, description_ids: Sequence[uuid.UUID]
    ) -> None:
        for place, description_id in enumerate(description_ids, start=1):
            found = self.find(album_id, description_id)
            if found and found.photo_id is None:
                self.positions[description_id] = place

    def count_standalone(self, album_id: uuid.UUID) -> int:
        return len(self.list_standalone(album_id, len(self.descriptions), None))

    def put_on_photo(self, description: Description) -> None:
        assert description.photo_id is not None
        current = self.of_photo(description.album_id, description.photo_id)
        if current is None:
            self.add(description)
            return
        self.descriptions[current.id] = replace(
            current, text=description.text, written_by=description.written_by
        )

    def change_text(self, description: Description) -> None:
        if self.find(description.album_id, description.id):
            self.descriptions[description.id] = description

    def delete(self, album_id: uuid.UUID, description_id: uuid.UUID) -> None:
        if self.find(album_id, description_id):
            del self.descriptions[description_id]
            self.positions.pop(description_id, None)

    def drop_photo(self, photo_id: uuid.UUID) -> None:
        """Lo que hace fk_description_photo al borrar la foto (RN-64)."""
        self.descriptions = {
            key: d for key, d in self.descriptions.items() if d.photo_id != photo_id
        }

    def view_of(self, description: Description) -> DescriptionView:
        by = description.written_by
        person = self._people.get(by) if by else None
        author = (
            DescriptionAuthor(
                person.first_name, person.paternal_surname, person.username
            )
            if person
            else None
        )
        return DescriptionView(
            description, author, position=self.positions.get(description.id)
        )
