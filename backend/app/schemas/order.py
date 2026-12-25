
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from backend.app.schemas.cart import CartItemResponse


class OrderPreviewResponse(BaseModel):

    confirmation_id: UUID

    cart_id: UUID
    cart_version: int

    restaurant_id: str
    restaurant_name: str

    items: list[CartItemResponse]

    total_amount: int
    budget: int

    delivery_address: str
    city: str

    distance_km: float
    eta_minutes: int

    requires_extra_confirmation: bool

    expires_at: datetime

    status: Literal["AWAITING_CONFIRMATION"]

    message: str
