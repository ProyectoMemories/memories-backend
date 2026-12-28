"""Álbumes y etiquetas → respuestas. No expone owner_id ni el último aviso anual."""

from typing import Literal

from app.modules.albums.adapters.presenters.responses import (
    AlbumListItemResponse,
    AlbumOwnerResponse,
    AlbumPageResponse,
    AlbumResponse,
    AlbumSummaryResponse,
    AlbumTagsResponse,
    TagResponse,
)
from app.modules.albums.entities.album import AlbumCover
from app.modules.albums.use_cases.list_my_albums import AlbumPage
from app.modules.albums.use_cases.ports import (
    AlbumAccess,
    AlbumDetail,
    AlbumListItem,
    VisibleTag,
)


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
        cover=_cover_kind(album.cover),
        cover_photo_id=album.cover.photo_id if album.cover else None,
        created_at=album.created_at,
        updated_at=album.updated_at,
    )


def present_album(access: AlbumAccess | AlbumDetail) -> AlbumResponse:
    """Un álbum abierto. Recién creado (AlbumAccess) todavía no tiene
    etiquetas, textos ni recuerdos."""
    detail = access if isinstance(access, AlbumDetail) else None
    return AlbumResponse(
        **present_album_summary(access).model_dump(),
        tags=_present_tags(detail.tags if detail else ()),
        standalone_description_count=(
            detail.standalone_description_count if detail else 0
        ),
        memory_count=detail.memory_count if detail else 0,
    )


def present_album_tags(tags: tuple[VisibleTag, ...]) -> AlbumTagsResponse:
    return AlbumTagsResponse(tags=_present_tags(tags))


def present_album_page(page: AlbumPage) -> AlbumPageResponse:
    return AlbumPageResponse(
        items=[_present_list_item(item) for item in page.items],
        next_cursor=page.next_cursor,
    )


def _present_list_item(item: AlbumListItem) -> AlbumListItemResponse:
    owner = item.owner
    return AlbumListItemResponse(
        **present_album_summary(item).model_dump(),
        owner=AlbumOwnerResponse(
            first_name=owner.first_name,
            paternal_surname=owner.paternal_surname,
            username=owner.username,
        ),
    )


def _present_tags(tags: tuple[VisibleTag, ...]) -> list[TagResponse]:
    return [TagResponse(name=tag.name, removable=tag.removable) for tag in tags]


def _cover_kind(cover: AlbumCover | None) -> Literal["photo", "upload"] | None:
    if cover is None:
        return None
    return "photo" if cover.photo_id is not None else "upload"
