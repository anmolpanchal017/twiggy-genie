
import logging

from fastapi import HTTPException
from postgrest.exceptions import APIError

from backend.app.api.dependencies import (
    AuthenticatedUser,
)

from backend.app.db.supabase import (
    get_admin_client,
)

from backend.app.schemas.cart import (
    CartResponse,
)


logger = logging.getLogger(__name__)


CART_ERRORS = {
    "PROFILE_NOT_FOUND": (
        404, "User profile not found."
    ),
    "DISH_NOT_FOUND": (
        404, "Dish not found."
    ),
    "CART_ITEM_NOT_FOUND": (
        404, "Dish not found in your cart."
    ),
    "INVALID_QUANTITY": (
        422, "Quantity must be between 1 and 99."
    ),
    "INVALID_ACTION": (
        400, "Invalid cart operation."
    ),
    "LOCATION_REQUIRED": (
        400, "Please configure your delivery location."
    ),
    "RESTAURANT_CITY_MISMATCH": (
        400, "Restaurant is outside your selected city."
    ),
    "RESTAURANT_CLOSED": (
        409, "Restaurant is currently closed."
    ),
    "RESTAURANT_CONFLICT": (
        409,
        "Your cart contains dishes from another restaurant. "
        "Clear your cart before switching restaurants."
    ),
    "DIET_VIOLATION": (
        422, "Cart violates your dietary preferences."
    ),
    "ALLERGEN_VIOLATION": (
        422, "Cart contains a restricted allergen."
    ),
    "BUDGET_EXCEEDED": (
        422, "Cart total exceeds your budget."
    ),
}


def handle_cart_error(exc: APIError):

    error_code = str(exc.message).strip()

    if error_code in CART_ERRORS:

        status_code, detail = CART_ERRORS[error_code]

        raise HTTPException(
            status_code=status_code,
            detail=detail,
        ) from exc

    logger.error(
        "Unexpected cart database error: %s",
        exc.code,
    )

    raise HTTPException(
        status_code=500,
        detail="Unable to process cart operation.",
    ) from exc


def view_cart(
    user: AuthenticatedUser,
) -> CartResponse:

    admin = get_admin_client()

    try:

        response = admin.rpc(
            "get_cart_snapshot",
            {
                "p_user_id": str(user.id),
            },
        ).execute()

        return CartResponse.model_validate(
            response.data
        )

    except APIError as exc:
        handle_cart_error(exc)


def mutate_cart(
    user: AuthenticatedUser,
    action: str,
    dish_id: str | None = None,
    quantity: int | None = None,
) -> CartResponse:

    admin = get_admin_client()

    try:

        response = admin.rpc(
            "mutate_cart",
            {
                "p_user_id": str(user.id),
                "p_action": action,
                "p_dish_id": dish_id,
                "p_quantity": quantity,
            },
        ).execute()

        return CartResponse.model_validate(
            response.data
        )

    except APIError as exc:
        handle_cart_error(exc)


def add_to_cart(
    user: AuthenticatedUser,
    dish_id: str,
    quantity: int,
) -> CartResponse:

    return mutate_cart(
        user=user,
        action="add",
        dish_id=dish_id,
        quantity=quantity,
    )


def update_cart_item(
    user: AuthenticatedUser,
    dish_id: str,
    quantity: int,
) -> CartResponse:

    return mutate_cart(
        user=user,
        action="update",
        dish_id=dish_id,
        quantity=quantity,
    )


def remove_cart_item(
    user: AuthenticatedUser,
    dish_id: str,
) -> CartResponse:

    return mutate_cart(
        user=user,
        action="remove",
        dish_id=dish_id,
    )


def clear_cart(
    user: AuthenticatedUser,
) -> CartResponse:

    return mutate_cart(
        user=user,
        action="clear",
    )
