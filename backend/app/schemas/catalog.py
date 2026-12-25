
from pydantic import BaseModel


class DishResponse(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    eta_minutes: int


class RestaurantResponse(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    distance_km: float
    eta_minutes: int
    min_dish_price: int
    matching_dishes: int
    matches: list[DishResponse]


class RestaurantSearchResponse(BaseModel):
    total: int
    restaurants: list[RestaurantResponse]


class MenuResponse(BaseModel):
    restaurant_id: str
    restaurant_name: str
    is_open: bool
    total: int
    dishes: list[DishResponse]
