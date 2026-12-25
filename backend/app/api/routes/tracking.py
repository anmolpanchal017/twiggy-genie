from datetime import datetime
from uuid import UUID
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from postgrest.exceptions import APIError
from backend.app.api.dependencies import get_current_user
from backend.app.db.supabase import get_admin_client

router = APIRouter(prefix="/api/orders", tags=["Orders"])
Status = Literal["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED","CANCELLED"]

class Event(BaseModel):
    status: Status
    message: str
    created_at: datetime

class Item(BaseModel):
    dish_id: str
    name: str
    quantity: int
    subtotal: int

class Tracking(BaseModel):
    order_id: UUID
    restaurant_id: str
    restaurant_name: str
    status: Status
    can_cancel: bool
    total_amount: int
    eta_minutes: int
    estimated_delivery_at: datetime
    created_at: datetime
    delivered_at: datetime | None
    cancelled_at: datetime | None
    items: list[Item]
    history: list[Event]

class Cancel(BaseModel):
    reason: str = Field("Cancelled by user", min_length=1,max_length=250)

def progress(user, order_id, reason=None):
    try:
        data=get_admin_client().rpc("order_progress",dict(p_user_id=str(user.id),p_order_id=str(order_id),p_cancel=reason)).execute().data
    except APIError as e:
        if e.message=="ORDER_NOT_FOUND":
            raise HTTPException(404,"Order not found.") from e
        raise HTTPException(503,"Tracking unavailable.") from e
    if data.get("error"):
        raise HTTPException(409,"Preparation has started. Cancellation closed.")
    return Tracking.model_validate(data)

@router.get("/{order_id}/track")
def track(order_id:UUID,user=Depends(get_current_user))->Tracking:
    return progress(user,order_id)

@router.post("/{order_id}/cancel")
def cancel(order_id:UUID, data:Cancel,user=Depends(get_current_user))->Tracking:
    return progress(user,order_id,data.reason)

class Summary(BaseModel):
    order_id: UUID
    restaurant_id: str
    total_amount: int
    status: Status
    created_at: datetime

@router.get("")
def recent_orders(user=Depends(get_current_user))->list[Summary]:
    records=get_admin_client().rpc("list_my_orders",{"p_user_id":str(user.id)}).execute().data
    return [Summary.model_validate(row) for row in records]
