
from fastapi import APIRouter, Depends, Query

from backend.app.api.dependencies import (
    AuthenticatedUser,
    get_current_user,
)

from backend.app.schemas.catalog import (
    RestaurantSearchResponse,
    MenuResponse,
)

from backend.app.services import catalog_service


router = APIRouter(
    prefix="/api/restaurants",
    tags=["Restaurants"],
)


@router.get(
    "",
    response_model=RestaurantSearchResponse,
)
def search_restaurants(
    query: str | None = Query(None, max_length=100),
    cuisine: str | None = Query(None, max_length=100),
    max_price: int | None = Query(None, gt=0),
    min_rating: float | None = Query(None, ge=0, le=5),
    max_eta: int | None = Query(None, gt=0),
    veg_only: bool=False,
    max_spice: int | None=Query(None,ge=0,le=5),
    min_spice: int | None = Query(None, ge=0, le=5),
    limit: int = Query(20, ge=1, le=100),
    user: AuthenticatedUser = Depends(get_current_user),
):

    return catalog_service.search_restaurants(
        user=user,
        query=query,
        cuisine=cuisine,
        max_price=max_price,
        min_rating=min_rating,
        max_eta=max_eta,
        min_spice=min_spice, max_spice=max_spice, veg_only=veg_only,
        limit=limit,
    )


@router.get(
    "/{restaurant_id}/menu",
    response_model=MenuResponse,
)
def get_menu(
    restaurant_id: str,
    query: str | None = Query(None, max_length=100),
    max_price: int | None = Query(None, gt=0),
    max_eta: int | None = Query(None, gt=0),
    veg_only: bool=False,
    max_spice: int | None=Query(None,ge=0,le=5),
    min_spice: int | None = Query(None, ge=0, le=5),
    user: AuthenticatedUser = Depends(get_current_user),
):

    return catalog_service.get_menu(
        user=user,
        restaurant_id=restaurant_id,
        query=query,
        max_price=max_price,
        max_eta=max_eta,
        min_spice=min_spice, max_spice=max_spice, veg_only=veg_only,
    )
