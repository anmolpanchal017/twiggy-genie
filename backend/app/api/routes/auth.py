
from fastapi import APIRouter, Depends, status

from backend.app.api.dependencies import (
    AuthenticatedUser,
    get_current_user,
)
from backend.app.schemas.auth import (
    SignupRequest,
    LoginRequest,
    RefreshRequest,
    SignupResponse,
    TokenResponse,
    UserResponse,
    MessageResponse,
)
from backend.app.services import auth_service


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)


@router.post(
    "/signup",
    response_model=SignupResponse,
    status_code=status.HTTP_201_CREATED,
)
def signup(data: SignupRequest):
    return auth_service.signup(data)


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest):
    return auth_service.login(data)


@router.post("/refresh", response_model=TokenResponse)
def refresh(data: RefreshRequest):
    return auth_service.refresh_session(
        data.refresh_token
    )


@router.post("/logout", response_model=MessageResponse)
def logout(
    user: AuthenticatedUser = Depends(get_current_user),
):
    auth_service.logout(user.access_token)

    return MessageResponse(
        message="Logout successful."
    )


@router.get("/me", response_model=UserResponse)
def get_me(
    user: AuthenticatedUser = Depends(get_current_user),
):
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
    )
