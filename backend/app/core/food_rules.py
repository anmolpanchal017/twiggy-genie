
from math import radians, sin, cos, asin, sqrt, ceil


DIET_RULES = {
    "veg": {"veg"},
    "jain": {"veg"},
    "eggetarian": {"veg", "egg"},
    "nonveg": {"veg", "egg", "nonveg"},
}


ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "milk": "dairy",
    "eggs": "egg",
    "soybean": "soy",
    "soya": "soy",
    "tree nuts": "tree_nut",
    "tree nut": "tree_nut",
    "tree_nuts": "tree_nut",
}


def normalize_allergen(value: str) -> str:
    value = value.strip().lower()
    return ALLERGEN_ALIASES.get(value, value)


def is_dish_allowed(
    dish: dict,
    diet: str,
    user_allergens: list[str],
) -> bool:

    allowed_types = DIET_RULES.get(diet, set())

    if dish["veg_type"] not in allowed_types:
        return False

    if diet == "jain" and not dish["jain_friendly"]:
        return False

    if not isinstance(dish.get("allergens"), list):
        return False

    dish_allergens = {
        normalize_allergen(item)
        for item in dish["allergens"]
    }

    restricted_allergens = {
        normalize_allergen(item)
        for item in user_allergens
    }

    if dish_allergens & restricted_allergens:
        return False

    return True


def calculate_distance(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float,
) -> float:

    earth_radius = 6371

    lat1, lng1, lat2, lng2 = map(
        radians, [lat1, lng1, lat2, lng2]
    )

    dlat = lat2 - lat1
    dlng = lng2 - lng1

    a = (
        sin(dlat / 2) ** 2
        + cos(lat1) * cos(lat2)
        * sin(dlng / 2) ** 2
    )

    return 2 * earth_radius * asin(
        sqrt(min(1.0, max(0.0, a)))
    )


def calculate_eta(
    prep_minutes: int,
    distance_km: float,
) -> int:

    average_speed_kmph = 20

    travel_minutes = (
        distance_km / average_speed_kmph
    ) * 60

    return ceil(prep_minutes + travel_minutes)
