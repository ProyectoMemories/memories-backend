"""AlbumAccess → AlbumResponse. No expone owner_id ni el último aviso anual."""

from app.modules.albums.adapters.presenters.responses import (
    AlbumPageResponse,
    AlbumResponse,
)
from app.modules.albums.use_cases.list_my_albums import AlbumPage
from app.modules.albums.use_cases.ports import AlbumAccess


def present_album(access: AlbumAccess) -> AlbumResponse:
    album = access.album
    return AlbumResponse(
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


def present_album_page(page: AlbumPage) -> AlbumPageResponse:
    return AlbumPageResponse(
        items=[present_album(access) for access in page.items],
        next_cursor=page.next_cursor,
    )
