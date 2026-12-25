"""Authenticated, short-lived shared selections, separate from private carts."""

from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from postgrest.exceptions import APIError
from backend.app.api.dependencies import get_current_user
from backend.app.db.supabase import get_admin_client
from backend.app.services.cart_service import CART_ERRORS

router = APIRouter(tags=["Group orders"])
ERRORS = {
    **CART_ERRORS,
    "HOST_ONLY": (403, "Only the host can do that."),
    "EMPTY_CART": (409, "Add a dish to your cart first."),
    "GROUP_GONE": (404, "This invite has expired or the group has closed."),
    "GROUP_CHANGED": (409, "Selections changed. Review the latest list and try again."),
    "CART_CHANGED": (409, "The host cart changed. Please start a new group."),
    "CITY_REQUIRED": (409, "Choose the same city as the host before joining."),
    "UNSAFE_PICK": (422, "Dish unavailable or incompatible with group preferences."),
    "NO_PICKS": (409, "No new dishes to import."),
    "BUDGET_EXCEEDED": (422, "These picks exceed a participant or host budget."),
}


class Selection(BaseModel):
    action: Literal["create", "view", "set", "import", "close"]
    room: UUID | None = None
    dish: str | None = Field(None, max_length=30)
    qty: int | None = Field(None, ge=0, le=20)
    revision: int | None = Field(None, ge=0)


@router.post("/api/groups")
def group(data: Selection, user=Depends(get_current_user)):
    if data.action == "set" and (not data.dish or data.qty is None):
        raise HTTPException(422, "Dish and quantity required.")
    args = {"p_" + k: v for k, v in data.model_dump(mode="json").items()}
    args["p_user"] = str(user.id)
    try:
        return get_admin_client().rpc("food_group", args).execute().data
    except APIError as exc:
        status, detail = ERRORS.get(
            exc.message, (503, "Group service unavailable. Check migration 012.")
        )
        raise HTTPException(status, detail) from exc


def favourites(user):
    return (
        get_admin_client()
        .rpc("frequent_dishes", {"p_user": str(user.id)})
        .execute()
        .data
    )
