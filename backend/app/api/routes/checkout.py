from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from postgrest.exceptions import APIError
from pydantic import BaseModel, ConfigDict, StrictBool

from backend.app.api.dependencies import AuthenticatedUser, get_current_user
from backend.app.db.supabase import get_admin_client
from backend.app.services.order_service import handle_order_error

router = APIRouter(prefix="/api/orders", tags=["Orders"])


class PlaceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation_id: UUID
    confirmed: StrictBool
    extra_challenge_id: UUID | None = None
    extra_confirmed: StrictBool = False


class Placed(BaseModel):
    status: Literal["PLACED"]
    order_id: UUID
    total_amount: int
    eta_minutes: int
    estimated_delivery_at: datetime


class MoreApproval(BaseModel):
    status: Literal["EXTRA_CONFIRMATION_REQUIRED"]
    confirmation_id: UUID
    extra_challenge_id: UUID
    total_amount: int
    expires_at: datetime
    message: str


ERRORS = {
    "INVALID_CONFIRMATION": (404, "Confirmation not found."),
    "ALREADY_USED": (409, "Confirmation already used."),
    "STALE_PREVIEW": (409, "Order details changed. Preview again."),
    "EXPIRED_CONFIRMATION": (410, "Confirmation expired. Preview again."),
    "CONSENT_REQUIRED": (422, "Explicit confirmation required."),
    "EXTRA_APPROVAL_INVALID": (422, "Second approval missing or invalid."),
}


def place_order(user: AuthenticatedUser, data: PlaceRequest) -> Placed | MoreApproval:
    if not data.confirmed:
        raise HTTPException(422, "Explicit confirmation required.")
    args = {"p_user_id": str(user.id)}
    args.update({f"p_{k}": v for k, v in data.model_dump(mode="json").items()})
    try:
        result = get_admin_client().rpc("place_order", args).execute().data
    except APIError as exc:
        error = ERRORS.get(str(exc.message).strip())
        if error:
            raise HTTPException(*error) from exc
        handle_order_error(exc)
        raise
    if result["status"] == "EXTRA_CONFIRMATION_REQUIRED":
        return MoreApproval.model_validate(result)
    return Placed.model_validate(result)


@router.post("/place", status_code=201, response_model=Placed | MoreApproval,
             responses={202: {"model": MoreApproval}})
def checkout(data: PlaceRequest, response: Response,
             user: AuthenticatedUser = Depends(get_current_user)):
    result = place_order(user, data)
    if isinstance(result, MoreApproval):
        response.status_code = 202
    return result
