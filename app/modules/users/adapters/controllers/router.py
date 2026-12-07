"""Router de users, bajo /api/v1/users."""

from fastapi import APIRouter

from app.modules.auth.adapters.controllers.dependencies import CurrentUser
from app.modules.users.adapters.controllers.dependencies import UseCases
from app.modules.users.adapters.controllers.requests import UpdateProfileRequest
from app.modules.users.adapters.presenters.profile_presenter import present_profile
from app.modules.users.adapters.presenters.responses import ProfileResponse
from app.shared.adapters.error_presenter import ErrorResponse

router = APIRouter(prefix="/api/v1/users", tags=["users"])

_UNAUTHORIZED = {
    "model": ErrorResponse,
    "description": "Sin token, token vencido o sesión cerrada",
}


@router.get("/me", responses={401: _UNAUTHORIZED})
def get_my_profile(user: CurrentUser, use_cases: UseCases) -> ProfileResponse:
    """Datos de quien inició sesión (HU-01). El id sale del token (RNF-02)."""
    profile = use_cases.get_my_profile().execute(user.id)
    return present_profile(profile, is_superuser=user.is_superuser)


@router.patch(
    "/me",
    responses={
        401: _UNAUTHORIZED,
        422: {
            "model": ErrorResponse,
            "description": "Nombre vacío o campo no permitido (birth_date: RN-71)",
        },
    },
)
def update_my_profile(
    body: UpdateProfileRequest, user: CurrentUser, use_cases: UseCases
) -> ProfileResponse:
    """Cambia el nombre y los apellidos de quien inició sesión (HU-02, D83)."""
    profile = use_cases.update_my_profile().execute(user.id, body.to_changes())
    return present_profile(profile, is_superuser=user.is_superuser)
