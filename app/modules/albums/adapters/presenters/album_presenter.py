"""Álbumes y etiquetas → respuestas. No expone owner_id ni el último aviso anual."""

from app.modules.albums.adapters.presenters.responses import (
    AlbumPageResponse,
    AlbumResponse,
    AlbumSummaryResponse,
    AlbumTagsResponse,
    TagResponse,
)
from app.modules.albums.use_cases.list_my_albums import AlbumPage
from app.modules.albums.use_cases.ports import AlbumAccess, AlbumDetail, VisibleTag


def present_album_summary(access: AlbumAccess | AlbumDetail) -> AlbumSummaryResponse:
    album = access.album
    return AlbumSummaryResponse(
        id=album.id,
        name=album.name,
        base_category=album.category.base,
        custom_category=album.category.custom,
        description=album.description,
        date_start=album.dates.start,
        date_end=album.dates.end,
        role=access.role,
        created_at=album.created_at,
        updated_at=album.updated_at,
    )


def present_album(access: AlbumAccess | AlbumDetail) -> AlbumResponse:
    """Un álbum abierto. Recién creado (AlbumAccess) todavía no tiene etiquetas."""
    tags = access.tags if isinstance(access, AlbumDetail) else ()
    return AlbumResponse(
        **present_album_summary(access).model_dump(), tags=_present_tags(tags)
    )


def present_album_tags(tags: tuple[VisibleTag, ...]) -> AlbumTagsResponse:
    return AlbumTagsResponse(tags=_present_tags(tags))


def present_album_page(page: AlbumPage) -> AlbumPageResponse:
    return AlbumPageResponse(
        items=[present_album_summary(access) for access in page.items],
        next_cursor=page.next_cursor,
    )


def _present_tags(tags: tuple[VisibleTag, ...]) -> list[TagResponse]:
    return [TagResponse(name=tag.name, removable=tag.removable) for tag in tags]
