
import logging
import secrets
from uuid import uuid4

from fastapi import HTTPException

from backend.app.db.supabase import (
    get_admin_client,
    create_auth_client,
)

from backend.app.schemas.evaluation import (
    EvaluationRequest,
    EvaluationTokenResponse,
)


logger = logging.getLogger(__name__)


CITY_COORDINATES = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}


def create_evaluation_token(
    data: EvaluationRequest,
) -> EvaluationTokenResponse:

    admin = get_admin_client()

    unique_id = uuid4().hex

    email = f"eval-{unique_id}@twiggygenie.example"

    password = secrets.token_urlsafe(32)

    user_id = None

    try:
        # Step 1: Create a fresh confirmed user
        response = admin.auth.admin.create_user({
            "email": email,
            "password": password,
            "email_confirm": True,
            "user_metadata": {
                "full_name": "Evaluation User",
            },
            "app_metadata": {
                "evaluation_user": True,
            },
        })

        if not response.user:
            raise RuntimeError(
                "Evaluation user creation failed."
            )

        user_id = str(response.user.id)

        # Step 2: Configure user profile
        lat, lng = CITY_COORDINATES[data.city]

        profile_response = (
            admin.table("profiles")
            .update({
                "city": data.city,
                "address": f"Evaluation location, {data.city}",
                "lat": lat,
                "lng": lng,
                "diet": data.diet,
                "allergens": data.allergens,
                "default_budget": data.budget,
            })
            .eq("id", user_id)
            .execute()
        )

        if not profile_response.data:
            raise RuntimeError(
                "Evaluation profile update failed."
            )

        # Step 3: Generate a real user session
        auth_client = create_auth_client()

        session_response = (
            auth_client.auth.sign_in_with_password({
                "email": email,
                "password": password,
            })
        )

        if not session_response.session:
            raise RuntimeError(
                "Evaluation session creation failed."
            )

        # Step 4: Return the user's access token
        return EvaluationTokenResponse(
            token=session_response.session.access_token
        )

    except Exception as exc:

        logger.error(
            "Evaluation setup failed: %s",
            type(exc).__name__,
        )

        # Clean up incomplete evaluation users
        if user_id:
            try:
                admin.auth.admin.delete_user(user_id)

            except Exception:
                logger.error(
                    "Evaluation user cleanup failed."
                )

        raise HTTPException(
            status_code=503,
            detail="Unable to create evaluation session.",
        ) from exc
