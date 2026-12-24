
from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, HTTPException
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials,
)
from supabase_auth.errors import AuthApiError, AuthRetryableError

from backend.app.db.supabase import create_auth_client


bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    id: UUID
    email: str | None
    full_name: str
    access_token: str


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
) -> AuthenticatedUser:

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    client = create_auth_client()

    try:
        response = client.auth.get_user(token)

        if not response.user:
            raise HTTPException(
                status_code=401,
                detail="Invalid access token.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        user = response.user
        metadata = user.user_metadata or {}

        return AuthenticatedUser(
            id=UUID(str(user.id)),
            email=user.email,
            full_name=metadata.get("full_name", ""),
            access_token=token,
        )

    except AuthRetryableError:
        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable."
        )

    except AuthApiError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
