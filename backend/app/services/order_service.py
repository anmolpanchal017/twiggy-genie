
import logging

from fastapi import HTTPException
from postgrest.exceptions import APIError

from backend.app.api.dependencies import AuthenticatedUser
from backend.app.db.supabase import get_admin_client
from backend.app.schemas.order import OrderPreviewResponse


logger = logging.getLogger(__name__)


ORDER_ERRORS = {

    "PROFILE_NOT_FOUND": (
        404,
        "User profile not found."
    ),

    "EMPTY_CART": (
        400,
        "Your cart is empty."
    ),

    "LOCATION_REQUIRED": (
        400,
        "Please configure your delivery location."
    ),

    "RESTAURANT_NOT_FOUND": (
        404,
        "Restaurant not found."
    ),

    "RESTAURANT_CLOSED": (
        409,
        "Restaurant is currently closed."
    ),

    "RESTAURANT_CITY_MISMATCH": (
        400,
        "Restaurant is outside your selected city."
    ),

    "RESTAURANT_CONFLICT": (
        409,
        "Cart contains dishes from different restaurants."
    ),

    "DIET_VIOLATION": (
        422,
        "Cart violates your dietary preferences."
    ),

    "ALLERGEN_VIOLATION": (
        422,
        "Cart contains a restricted allergen."
    ),

    "BUDGET_EXCEEDED": (
        422,
        "Cart total exceeds your budget."
    ),

}


def handle_order_error(exc: APIError):

    error_message = str(exc.message).strip()

    if error_message in ORDER_ERRORS:

        status_code, detail = ORDER_ERRORS[error_message]

        raise HTTPException(
            status_code=status_code,
            detail=detail
        ) from exc

    logger.error(
        "Order database error: %s",
        exc.code
    )

    raise HTTPException(
        status_code=500,
        detail="Unable to process order request."
    ) from exc


def preview_order(
    user: AuthenticatedUser
) -> OrderPreviewResponse:

    try:

        response = (
            get_admin_client()
            .rpc(
                "preview_order",
                {
                    "p_user_id": str(user.id)
                }
            )
            .execute()
        )

        return OrderPreviewResponse.model_validate(
            response.data
        )

    except APIError as exc:

        handle_order_error(exc)
