"""Controller de albums, bajo /api/v1/albums (spec albums, A1)."""

from fastapi import APIRouter

from app.modules.auth.adapters.controllers.dependencies import CurrentUser

router = APIRouter(prefix="/api/v1/albums", tags=["albums"])

__all__ = ["CurrentUser", "router"]
