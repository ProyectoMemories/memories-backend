"""Router de auth: reúne los controllers bajo /api/v1/auth."""

from fastapi import APIRouter

from app.modules.auth.adapters.controllers import (
    account_controller,
    password_controller,
    registration_controller,
    session_controller,
)
from app.modules.auth.adapters.presenters.refresh_cookie import AUTH_PREFIX

router = APIRouter(prefix=AUTH_PREFIX, tags=["auth"])
router.include_router(registration_controller.router)
router.include_router(session_controller.router)
router.include_router(password_controller.router)
router.include_router(account_controller.router)
