
from fastapi import APIRouter, Depends

from backend.app.api.dependencies import (
    AuthenticatedUser,
    get_current_user,
)

from backend.app.schemas.order import (
    OrderPreviewResponse,
)

from backend.app.services.order_service import (
    preview_order,
)


router = APIRouter(
    prefix="/api/orders",
    tags=["Orders"]
)


@router.post(
    "/preview",
    response_model=OrderPreviewResponse
)
def create_order_preview(
    user: AuthenticatedUser = Depends(get_current_user)
):

    return preview_order(user)
