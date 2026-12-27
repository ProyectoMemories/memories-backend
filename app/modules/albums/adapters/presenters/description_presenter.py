"""Descripciones → respuestas."""

from app.modules.albums.adapters.presenters.description_cursor import (
    encode_description_cursor,
)
from app.modules.albums.adapters.presenters.description_responses import (
    DescriptionAuthorResponse,
    DescriptionPageResponse,
    DescriptionResponse,
)
from app.modules.albums.use_cases.description_ports import (
    DescriptionPage,
    DescriptionView,
)


def present_description(view: DescriptionView) -> DescriptionResponse:
    description, author = view.description, view.author
    return DescriptionResponse(
        id=description.id,
        photo_id=description.photo_id,
        text=description.text,
        written_by=(
            DescriptionAuthorResponse(
                first_name=author.first_name,
                paternal_surname=author.paternal_surname,
                username=author.username,
            )
            if author
            else None
        ),
        created_at=description.created_at,
        updated_at=description.updated_at,
        can_change=view.can_change,
        can_delete=view.can_delete,
    )


def present_description_page(page: DescriptionPage) -> DescriptionPageResponse:
    return DescriptionPageResponse(
        items=[present_description(view) for view in page.items],
        next_cursor=encode_description_cursor(page.next_cursor),
    )
