
from fastapi import HTTPException
from backend.app.core.food_terms import CATEGORIES, canonical_query
from backend.app.db.supabase import get_admin_client

from backend.app.api.dependencies import AuthenticatedUser

from backend.app.db.supabase import create_user_client

from backend.app.services.profile_service import get_profile

from backend.app.core.food_rules import (
    is_dish_allowed,
    calculate_distance,
    calculate_eta,
)

from backend.app.schemas.catalog import (
    DishResponse,
    RestaurantResponse,
    RestaurantSearchResponse,
    MenuResponse,
)


def require_location(profile):

    if (
        not profile.city
        or profile.lat is None
        or profile.lng is None
    ):
        raise HTTPException(
            status_code=400,
            detail="Please configure your delivery location.",
        )


def get_distance(profile, restaurant):

    return calculate_distance(
        profile.lat,
        profile.lng,
        restaurant["lat"],
        restaurant["lng"],
    )


def normalize_search(value: str | None) -> str | None:
    """Handle tabs and repeated spaces pasted into REST and MCP fields."""
    return " ".join(value.split()) or None if value else None


def filter_dishes(
    dishes,
    profile,
    distance,
    budget,
    query=None,
    max_eta=None,
    min_spice=None,
    max_spice=None, veg_only=False, exclude=None,
):

    query = canonical_query(normalize_search(query))
    results = []

    for dish in dishes:

        if not is_dish_allowed(
            dish,
            profile.diet,
            profile.allergens,
        ):
            continue

        if max_spice is not None and dish["spice_level"] > max_spice: continue
        if veg_only and dish["veg_type"]!="veg": continue
        if exclude and not is_dish_allowed(dish,profile.diet,exclude): continue
        if dish["price"] > budget:
            continue

        if query in CATEGORIES:
            if not CATEGORIES[query].search(dish["name"]):
                continue
        elif query and query.lower() not in dish["name"].lower():
            continue

        if (
            min_spice is not None
            and dish["spice_level"] < min_spice
        ):
            continue

        eta = calculate_eta(
            dish["prep_minutes"],
            distance,
        )

        if max_eta is not None and eta > max_eta:
            continue

        results.append(
            DishResponse(
                **dish,
                eta_minutes=eta,
            )
        )

    return sorted(
        results,
        key=lambda item: (-item.rating, item.price),
    )


def search_restaurants(
    user: AuthenticatedUser | None,
    query: str | None = None,
    cuisine: str | None = None,
    max_price: int | None = None,
    min_rating: float | None = None,
    max_eta: int | None = None,
    min_spice: int | None = None,
    max_spice=None, veg_only=False, exclude=None,
    limit: int = 20,
    guest=None,
):

    profile = get_profile(user) if user else guest

    require_location(profile)

    budget = min(
        profile.default_budget,
        max_price if max_price is not None
        else profile.default_budget,
    )

    client = create_user_client(user.access_token) if user else get_admin_client()

    restaurants = (
        client.table("restaurants")
        .select(
            "id,name,city,cuisine,lat,lng,"
            "rating,open_hours,is_open,price_band"
        )
        .eq("city", profile.city)
        .eq("is_open", True)
        .execute()
        .data
    )

    if not restaurants:
        return RestaurantSearchResponse(
            total=0,
            restaurants=[],
        )

    restaurant_ids = [
        restaurant["id"]
        for restaurant in restaurants
    ]

    dishes = (
        client.table("dishes")
        .select(
            "id,restaurant_id,name,veg_type,"
            "jain_friendly,spice_level,allergens,"
            "price,prep_minutes,rating"
        )
        .in_("restaurant_id", restaurant_ids)
        .lte("price", budget)
        .execute()
        .data
    )

    grouped_dishes = {}

    for dish in dishes:
        grouped_dishes.setdefault(
            dish["restaurant_id"], []
        ).append(dish)

    query = canonical_query(normalize_search(query))
    cuisine = normalize_search(cuisine)
    results = []

    for restaurant in restaurants:

        if cuisine and cuisine.lower() not in restaurant["cuisine"].lower():
            continue

        if (
            min_rating is not None
            and restaurant["rating"] < min_rating
        ):
            continue

        distance = get_distance(profile, restaurant)

        dish_query = query

        if query and query not in CATEGORIES and (
            query.lower() in restaurant["name"].lower()
            or query.lower() in restaurant["cuisine"].lower()
        ):
            dish_query = None

        matching = filter_dishes(
            dishes=grouped_dishes.get(
                restaurant["id"], []
            ),
            profile=profile,
            distance=distance,
            budget=budget,
            query=dish_query,
            max_eta=max_eta,
            min_spice=min_spice,max_spice=max_spice,veg_only=veg_only,exclude=exclude,
        )

        if not matching:
            continue

        results.append(
            RestaurantResponse(
                **restaurant,
                distance_km=round(distance, 2),
                eta_minutes=min(
                    dish.eta_minutes
                    for dish in matching
                ),
                min_dish_price=min(
                    dish.price
                    for dish in matching
                ),
                matching_dishes=len(matching), matches=matching[:4],
            )
        )

    results.sort(
        key=lambda item: (
            -item.rating,
            item.eta_minutes,
        )
    )

    return RestaurantSearchResponse(
        total=len(results),
        restaurants=results[:limit],
    )


def get_menu(
    user: AuthenticatedUser | None,
    restaurant_id: str,
    query: str | None = None,
    max_price: int | None = None,
    max_eta: int | None = None,
    guest=None,
    min_spice: int | None = None,
    max_spice=None, veg_only=False, exclude=None,
):

    profile = get_profile(user) if user else guest

    require_location(profile)

    client = create_user_client(user.access_token) if user else get_admin_client()

    restaurants = (
        client.table("restaurants")
        .select(
            "id,name,city,lat,lng,is_open"
        )
        .eq("id", restaurant_id)
        .eq("city", profile.city)
        .limit(1)
        .execute()
        .data
    )

    if not restaurants:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found in your city.",
        )

    restaurant = restaurants[0]

    budget = min(
        profile.default_budget,
        max_price if max_price is not None
        else profile.default_budget,
    )

    distance = get_distance(profile, restaurant)

    dishes = (
        client.table("dishes")
        .select(
            "id,restaurant_id,name,veg_type,"
            "jain_friendly,spice_level,allergens,"
            "price,prep_minutes,rating"
        )
        .eq("restaurant_id", restaurant_id)
        .lte("price", budget)
        .execute()
        .data
    )

    matching = filter_dishes(
        dishes=dishes,
        profile=profile,
        distance=distance,
        budget=budget,
        query=query,
        max_eta=max_eta,
        min_spice=min_spice,max_spice=max_spice,veg_only=veg_only,exclude=exclude,
    )

    return MenuResponse(
        restaurant_id=restaurant_id,
        restaurant_name=restaurant["name"],
        is_open=restaurant["is_open"],
        total=len(matching),
        dishes=matching,
    )
