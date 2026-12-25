
from uuid import UUID

from pydantic import BaseModel, Field


class AddCartItemRequest(BaseModel):

    dish_id: str = Field(
        min_length=1,
        max_length=50,
    )

    quantity: int = Field(
        default=1,
        ge=1,
        le=99,
    )


class UpdateCartItemRequest(BaseModel):

    quantity: int = Field(
        ge=1,
        le=99,
    )


class CartItemResponse(BaseModel):

    dish_id: str
    name: str
    quantity: int
    unit_price: int
    subtotal: int
    veg_type: str
    jain_friendly: bool
    allergens: list[str]


class CartResponse(BaseModel):

    cart_id: UUID | None = None
    restaurant_id: str | None = None
    restaurant_name: str | None = None
    version: int | None = None

    items: list[CartItemResponse]

    total_quantity: int
    total_amount: int

    budget: int
    remaining_budget: int
    within_budget: bool
