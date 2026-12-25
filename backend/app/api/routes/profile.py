
from fastapi import APIRouter, Depends

from backend.app.api.dependencies import (
    AuthenticatedUser,
    get_current_user,
)

from backend.app.schemas.profile import (
    ProfileResponse,
    ProfileUpdate,
)

from backend.app.services import profile_service


router = APIRouter(
    prefix="/api/profile",
    tags=["Profile"],
)


@router.get("", response_model=ProfileResponse)
def get_profile(
    user: AuthenticatedUser = Depends(get_current_user),
):
    return profile_service.get_profile(user)


@router.patch("", response_model=ProfileResponse)
def update_profile(
    data: ProfileUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
):
    return profile_service.update_profile(user, data)
