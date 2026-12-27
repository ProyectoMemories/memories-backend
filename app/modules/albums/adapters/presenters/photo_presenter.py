"""Fotos → respuestas."""

from app.modules.albums.adapters.presenters.description_presenter import (
    present_description,
)
from app.modules.albums.adapters.presenters.photo_cursor import encode_cursor
from app.modules.albums.adapters.presenters.photo_responses import (
    LocationResponse,
    PhotoPageResponse,
    PhotoResponse,
    PhotoUploaderResponse,
)
from app.modules.albums.use_cases.photo_ports import PhotoPage, PhotoView


def present_photo(view: PhotoView) -> PhotoResponse:
    photo, uploader = view.photo, view.uploader
    return PhotoResponse(
        id=photo.id,
        taken_on=photo.taken_on.value,
        date_precision=photo.taken_on.precision.value,
        width_px=photo.width_px,
        height_px=photo.height_px,
        uploaded_by=(
            PhotoUploaderResponse(
                first_name=uploader.first_name,
                paternal_surname=uploader.paternal_surname,
                username=uploader.username,
            )
            if uploader
            else None
        ),
        created_at=photo.created_at,
        location=(
            LocationResponse(
                name=photo.location.name,
                latitude=float(photo.location.latitude),
                longitude=float(photo.location.longitude),
            )
            if photo.location
            else None
        ),
        description=(
            present_description(view.description) if view.description else None
        ),
    )


def present_photo_page(page: PhotoPage) -> PhotoPageResponse:
    return PhotoPageResponse(
        items=[present_photo(view) for view in page.items],
        next_cursor=encode_cursor(page.next_cursor),
    )
