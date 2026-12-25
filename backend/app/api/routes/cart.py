
from fastapi import APIRouter, Depends

from backend.app.api.dependencies import (
    AuthenticatedUser,
    get_current_user,
)

from backend.app.schemas.cart import (
    AddCartItemRequest,
    UpdateCartItemRequest,
    CartResponse,
)

from backend.app.services import cart_service


router = APIRouter(
    prefix="/api/cart",
    tags=["Cart"],
)


@router.get(
    "",
    response_model=CartResponse,
)
def view_cart(
    user: AuthenticatedUser = Depends(get_current_user),
):

    return cart_service.view_cart(user)


@router.post(
    "/items",
    response_model=CartResponse,
)
def add_to_cart(
    data: AddCartItemRequest,
    user: AuthenticatedUser = Depends(get_current_user),
):

    return cart_service.add_to_cart(
        user=user,
        dish_id=data.dish_id,
        quantity=data.quantity,
    )


@router.patch(
    "/items/{dish_id}",
    response_model=CartResponse,
)
def update_cart_item(
    dish_id: str,
    data: UpdateCartItemRequest,
    user: AuthenticatedUser = Depends(get_current_user),
):

    return cart_service.update_cart_item(
        user=user,
        dish_id=dish_id,
        quantity=data.quantity,
    )


@router.delete(
    "/items/{dish_id}",
    response_model=CartResponse,
)
def remove_cart_item(
    dish_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
):

    return cart_service.remove_cart_item(
        user=user,
        dish_id=dish_id,
    )


@router.delete(
    "",
    response_model=CartResponse,
)
def clear_cart(
    user: AuthenticatedUser = Depends(get_current_user),
):

    return cart_service.clear_cart(user)
