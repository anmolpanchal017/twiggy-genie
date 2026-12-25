
from fastapi import HTTPException
from postgrest.exceptions import APIError

from backend.app.api.dependencies import AuthenticatedUser
from backend.app.db.supabase import create_user_client
from backend.app.schemas.profile import (
    ProfileResponse,
    ProfileUpdate,
)


def get_profile(user: AuthenticatedUser) -> ProfileResponse:
    client = create_user_client(user.access_token)

    try:
        response = (
            client.table("profiles")
            .select("*")
            .eq("id", str(user.id))
            .limit(1)
            .execute()
        )

        if not response.data:
            raise HTTPException(
                status_code=404,
                detail="User profile not found.",
            )

        return ProfileResponse.model_validate(
            response.data[0]
        )

    except APIError:
        raise HTTPException(
            status_code=500,
            detail="Unable to fetch user profile.",
        )


def update_profile(
    user: AuthenticatedUser,
    data: ProfileUpdate,
) -> ProfileResponse:

    updates = data.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No profile fields provided.",
        )

    nullable_fields = {"city", "lat", "lng"}

    for field, value in updates.items():
        if value is None and field not in nullable_fields:
            raise HTTPException(
                status_code=422,
                detail=f"{field} cannot be null.",
            )

    current = get_profile(user)

    if (
        "city" in updates
        and updates["city"] != current.city
    ):
        updates.setdefault("lat", None)
        updates.setdefault("lng", None)
        updates.setdefault("address", "")

    elif (
        "address" in updates
        and updates["address"] != current.address
    ):
        updates.setdefault("lat", None)
        updates.setdefault("lng", None)

    final_lat = updates.get("lat", current.lat)
    final_lng = updates.get("lng", current.lng)

    if (final_lat is None) != (final_lng is None):
        raise HTTPException(
            status_code=422,
            detail="Latitude and longitude must be provided together.",
        )

    client = create_user_client(user.access_token)

    try:
        response = (
            client.table("profiles")
            .update(updates)
            .eq("id", str(user.id))
            .execute()
        )

        if not response.data:
            raise HTTPException(
                status_code=404,
                detail="User profile not found.",
            )

        return ProfileResponse.model_validate(
            response.data[0]
        )

    except APIError:
        raise HTTPException(
            status_code=500,
            detail="Unable to update user profile.",
        )
