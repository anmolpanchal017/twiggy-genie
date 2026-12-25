
BEGIN;

CREATE OR REPLACE FUNCTION public.preview_order(
    p_user_id UUID
)
RETURNS JSONB
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
    v_profile public.profiles%ROWTYPE;
    v_cart public.carts%ROWTYPE;
    v_restaurant public.restaurants%ROWTYPE;
    v_confirmation public.order_confirmations%ROWTYPE;

    v_snapshot JSONB;
    v_cart_data JSONB;

    v_total BIGINT;
    v_prep_minutes INTEGER;
    v_distance DOUBLE PRECISION;
    v_eta INTEGER;

BEGIN

    -- 1. Lock and validate user profile

    SELECT *
    INTO v_profile
    FROM public.profiles
    WHERE id = p_user_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'PROFILE_NOT_FOUND';
    END IF;

    IF v_profile.city IS NULL
        OR v_profile.lat IS NULL
        OR v_profile.lng IS NULL
        OR btrim(v_profile.address) = ''
    THEN
        RAISE EXCEPTION 'LOCATION_REQUIRED';
    END IF;


    -- 2. Lock and validate cart

    SELECT *
    INTO v_cart
    FROM public.carts
    WHERE user_id = p_user_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'EMPTY_CART';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM public.cart_items
        WHERE cart_id = v_cart.id
    ) THEN
        RAISE EXCEPTION 'EMPTY_CART';
    END IF;


    -- 3. Validate restaurant

    SELECT *
    INTO v_restaurant
    FROM public.restaurants
    WHERE id = v_cart.restaurant_id
    FOR SHARE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'RESTAURANT_NOT_FOUND';
    END IF;

    IF NOT v_restaurant.is_open THEN
        RAISE EXCEPTION 'RESTAURANT_CLOSED';
    END IF;

    IF v_restaurant.city <> v_profile.city THEN
        RAISE EXCEPTION 'RESTAURANT_CITY_MISMATCH';
    END IF;


    -- Lock current dish records

    PERFORM d.id
    FROM public.dishes d
    JOIN public.cart_items ci
        ON ci.dish_id = d.id
    WHERE ci.cart_id = v_cart.id
    ORDER BY d.id
    FOR SHARE OF d;


    -- 4. Validate restaurant consistency

    IF EXISTS (
        SELECT 1
        FROM public.cart_items ci
        JOIN public.dishes d
            ON d.id = ci.dish_id
        WHERE ci.cart_id = v_cart.id
        AND d.restaurant_id <> v_cart.restaurant_id
    ) THEN
        RAISE EXCEPTION 'RESTAURANT_CONFLICT';
    END IF;


    -- 5. Validate dietary preferences

    IF EXISTS (
        SELECT 1
        FROM public.cart_items ci
        JOIN public.dishes d
            ON d.id = ci.dish_id
        WHERE ci.cart_id = v_cart.id
        AND NOT (
            CASE v_profile.diet
                WHEN 'veg' THEN
                    d.veg_type = 'veg'

                WHEN 'jain' THEN
                    d.veg_type = 'veg'
                    AND d.jain_friendly

                WHEN 'eggetarian' THEN
                    d.veg_type IN ('veg', 'egg')

                WHEN 'nonveg' THEN
                    d.veg_type IN (
                        'veg', 'egg', 'nonveg'
                    )

                ELSE FALSE
            END
        )
    ) THEN
        RAISE EXCEPTION 'DIET_VIOLATION';
    END IF;


    -- 6. Validate allergens

    IF EXISTS (
        SELECT 1
        FROM public.cart_items ci
        JOIN public.dishes d
            ON d.id = ci.dish_id

        CROSS JOIN LATERAL
            unnest(d.allergens) AS da(allergen)

        CROSS JOIN LATERAL
            unnest(v_profile.allergens) AS ua(allergen)

        WHERE ci.cart_id = v_cart.id

        AND public.normalize_food_allergen(da.allergen)
            = public.normalize_food_allergen(ua.allergen)
    ) THEN
        RAISE EXCEPTION 'ALLERGEN_VIOLATION';
    END IF;


    -- 7. Calculate order total and preparation time

    SELECT
        COALESCE(SUM(
            d.price::BIGINT * ci.quantity
        ), 0),

        COALESCE(MAX(d.prep_minutes), 0)

    INTO v_total, v_prep_minutes

    FROM public.cart_items ci
    JOIN public.dishes d
        ON d.id = ci.dish_id

    WHERE ci.cart_id = v_cart.id;

    IF v_total <= 0 THEN
        RAISE EXCEPTION 'EMPTY_CART';
    END IF;

    IF v_total > v_profile.default_budget THEN
        RAISE EXCEPTION 'BUDGET_EXCEEDED';
    END IF;


    -- 8. Calculate distance using Haversine formula

    v_distance := 6371 * 2 * asin(
        sqrt(
            LEAST(
                1.0,
                GREATEST(
                    0.0,

                    power(
                        sin(
                            radians(
                                v_restaurant.lat
                                - v_profile.lat
                            ) / 2
                        ), 2
                    )

                    +

                    cos(radians(v_profile.lat))
                    * cos(radians(v_restaurant.lat))

                    * power(
                        sin(
                            radians(
                                v_restaurant.lng
                                - v_profile.lng
                            ) / 2
                        ), 2
                    )
                )
            )
        )
    );


    -- 9. Calculate estimated delivery time

    v_eta := CEIL(
        v_prep_minutes
        + (v_distance / 20.0) * 60
    )::INTEGER;


    -- 10. Generate immutable order snapshot

    v_cart_data := public.get_cart_snapshot(
        p_user_id
    );

    v_snapshot := jsonb_build_object(
        'cart', v_cart_data,

        'profile', jsonb_build_object(
            'city', v_profile.city,
            'address', v_profile.address,
            'lat', v_profile.lat,
            'lng', v_profile.lng,
            'diet', v_profile.diet,
            'allergens', v_profile.allergens,
            'budget', v_profile.default_budget,
            'updated_at', v_profile.updated_at
        ),

        'eta_minutes', v_eta,
        'distance_km',
            ROUND(v_distance::NUMERIC, 2)
    );


    -- 11. Generate confirmation ID

    INSERT INTO public.order_confirmations (
        user_id,
        cart_id,
        cart_version,
        snapshot,
        total_amount,
        requires_extra_confirmation,
        expires_at
    )

    VALUES (
        p_user_id,
        v_cart.id,
        v_cart.version,
        v_snapshot,
        v_total,
        v_total > 2000,
        NOW() + INTERVAL '5 minutes'
    )

    RETURNING *
    INTO v_confirmation;


    -- 12. Return preview response

    RETURN jsonb_build_object(
        'confirmation_id', v_confirmation.id,
        'cart_id', v_cart.id,
        'cart_version', v_cart.version,

        'restaurant_id', v_restaurant.id,
        'restaurant_name', v_restaurant.name,

        'items', v_cart_data -> 'items',

        'total_amount', v_total,
        'budget', v_profile.default_budget,

        'delivery_address', v_profile.address,
        'city', v_profile.city,

        'distance_km',
            ROUND(v_distance::NUMERIC, 2),

        'eta_minutes', v_eta,

        'requires_extra_confirmation',
            v_confirmation.requires_extra_confirmation,

        'expires_at', v_confirmation.expires_at,

        'status', 'AWAITING_CONFIRMATION',

        'message',
            'Please confirm before placing your order.'
    );

END;
$$;


-- Restrict direct access to trusted backend

REVOKE ALL ON FUNCTION
    public.preview_order(UUID)
FROM PUBLIC, anon, authenticated;

GRANT EXECUTE ON FUNCTION
    public.preview_order(UUID)
TO service_role;

COMMIT;
