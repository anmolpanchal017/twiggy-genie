
BEGIN;

-- Restaurant catalogue
CREATE TABLE public.restaurants (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    cuisine TEXT NOT NULL,
    description TEXT NOT NULL,
    lat DOUBLE PRECISION NOT NULL
        CHECK (lat BETWEEN -90 AND 90),
    lng DOUBLE PRECISION NOT NULL
        CHECK (lng BETWEEN -180 AND 180),
    rating NUMERIC(2,1) NOT NULL
        CHECK (rating BETWEEN 0 AND 5),
    open_hours TEXT NOT NULL,
    is_open BOOLEAN NOT NULL DEFAULT TRUE,
    price_band SMALLINT NOT NULL
        CHECK (price_band BETWEEN 1 AND 4),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Dish catalogue
CREATE TABLE public.dishes (
    id TEXT PRIMARY KEY,
    restaurant_id TEXT NOT NULL
        REFERENCES public.restaurants(id)
        ON DELETE RESTRICT,
    name TEXT NOT NULL,
    veg_type TEXT NOT NULL
        CHECK (veg_type IN ('veg', 'egg', 'nonveg')),
    jain_friendly BOOLEAN NOT NULL,
    spice_level SMALLINT NOT NULL
        CHECK (spice_level BETWEEN 1 AND 5),
    allergens TEXT[] NOT NULL DEFAULT '{}',
    price INTEGER NOT NULL CHECK (price > 0),
    prep_minutes INTEGER NOT NULL
        CHECK (prep_minutes > 0),
    rating NUMERIC(2,1) NOT NULL
        CHECK (rating BETWEEN 0 AND 5),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Search indexes
CREATE INDEX idx_restaurants_city_open
    ON public.restaurants(city, is_open);

CREATE INDEX idx_restaurants_cuisine
    ON public.restaurants(cuisine);

CREATE INDEX idx_dishes_restaurant
    ON public.dishes(restaurant_id);

CREATE INDEX idx_dishes_veg_type
    ON public.dishes(veg_type);

CREATE INDEX idx_dishes_price
    ON public.dishes(price);

CREATE INDEX idx_dishes_allergens
    ON public.dishes USING GIN(allergens);

-- Enable Row Level Security
ALTER TABLE public.restaurants
    ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.dishes
    ENABLE ROW LEVEL SECURITY;

-- Restrict catalogue access to authenticated users
REVOKE ALL ON public.restaurants, public.dishes
    FROM anon, authenticated;

GRANT SELECT ON public.restaurants, public.dishes
    TO authenticated;

GRANT ALL ON public.restaurants, public.dishes
    TO service_role;

CREATE POLICY "Authenticated users can read restaurants"
    ON public.restaurants
    FOR SELECT
    TO authenticated
    USING (TRUE);

CREATE POLICY "Authenticated users can read dishes"
    ON public.dishes
    FOR SELECT
    TO authenticated
    USING (TRUE);

COMMIT;
