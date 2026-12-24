
from fastapi import HTTPException, status
from supabase_auth.errors import AuthApiError, AuthRetryableError

from backend.app.db.supabase import create_auth_client
from backend.app.schemas.auth import (
    SignupRequest,
    LoginRequest,
    SignupResponse,
    TokenResponse,
    UserResponse,
)


def serialize_user(user) -> UserResponse:
    metadata = user.user_metadata or {}

    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=metadata.get("full_name", ""),
    )


def serialize_session(session, user) -> TokenResponse:
    return TokenResponse(
        access_token=session.access_token,
        refresh_token=session.refresh_token,
        expires_in=session.expires_in,
        user=serialize_user(user),
    )


def signup(data: SignupRequest) -> SignupResponse:
    client = create_auth_client()

    try:
        response = client.auth.sign_up({
            "email": str(data.email),
            "password": data.password,
            "options": {
                "data": {
                    "full_name": data.full_name
                }
            }
        })

        if not response.user:
            raise HTTPException(
                status_code=400,
                detail="Unable to create account."
            )

        session = None

        if response.session:
            session = serialize_session(
                response.session,
                response.user
            )

        return SignupResponse(
            message=(
                "Signup successful."
                if session
                else "Check your email to confirm signup."
            ),
            user=serialize_user(response.user),
            session=session,
        )

    except AuthRetryableError:
        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable."
        )

    except AuthApiError as exc:
        print("[SIGNUP ERROR]")
        print(f"Status: {exc.status}")
        print(f"Code: {getattr(exc, 'code', None)}")
        print(f"Message: {exc.message}")

        if exc.status == 429:
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Try again later."
            )

        raise HTTPException(
            status_code=400,
            detail="Unable to complete signup."
        )


def login(data: LoginRequest) -> TokenResponse:
    client = create_auth_client()

    try:
        response = client.auth.sign_in_with_password({
            "email": str(data.email),
            "password": data.password,
        })

        if not response.session or not response.user:
            raise HTTPException(
                status_code=401,
                detail="Invalid login credentials."
            )

        return serialize_session(
            response.session,
            response.user
        )

    except AuthRetryableError:
        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable."
        )

    except AuthApiError as exc:
        if exc.status == 429:
            raise HTTPException(
                status_code=429,
                detail="Too many login attempts."
            )

        raise HTTPException(
            status_code=401,
            detail="Invalid login credentials."
        )


def refresh_session(refresh_token: str) -> TokenResponse:
    client = create_auth_client()

    try:
        response = client.auth.refresh_session(refresh_token)

        if not response.session or not response.user:
            raise HTTPException(
                status_code=401,
                detail="Invalid refresh token."
            )

        return serialize_session(
            response.session,
            response.user
        )

    except AuthRetryableError:
        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable."
        )

    except AuthApiError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired refresh token."
        )


def logout(access_token: str):
    client = create_auth_client()

    try:
        client.auth.admin.sign_out(
            access_token,
            scope="local"
        )

    except AuthRetryableError:
        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable."
        )

    except AuthApiError:
        raise HTTPException(
            status_code=401,
            detail="Unable to revoke session."
        )
