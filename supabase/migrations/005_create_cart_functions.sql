
BEGIN;

-- ==========================================
-- 1. ALLERGEN NORMALIZATION
-- ==========================================

CREATE OR REPLACE FUNCTION public.normalize_food_allergen(
    p_value TEXT
)
RETURNS TEXT
LANGUAGE SQL
IMMUTABLE
SET search_path = ''
AS $$
    SELECT CASE lower(btrim(p_value))
        WHEN 'peanuts' THEN 'peanut'
        WHEN 'groundnut' THEN 'peanut'
        WHEN 'groundnuts' THEN 'peanut'
        WHEN 'milk' THEN 'dairy'
        WHEN 'eggs' THEN 'egg'
        WHEN 'soybean' THEN 'soy'
        WHEN 'soya' THEN 'soy'
        WHEN 'tree nuts' THEN 'tree_nuts'
        WHEN 'tree nut' THEN 'tree_nuts'
        ELSE lower(btrim(p_value))
    END;
$$;


-- ==========================================
-- 2. GET COMPLETE CART SNAPSHOT
-- ==========================================

CREATE OR REPLACE FUNCTION public.get_cart_snapshot(
    p_user_id UUID
)
RETURNS JSONB
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
    v_profile public.profiles%ROWTYPE;
    v_cart public.carts%ROWTYPE;
    v_items JSONB;
    v_total BIGINT;
    v_quantity BIGINT;
BEGIN

    SELECT *
    INTO v_profile
    FROM public.profiles
    WHERE id = p_user_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'PROFILE_NOT_FOUND';
    END IF;

    SELECT *
    INTO v_cart
    FROM public.carts
    WHERE user_id = p_user_id;

    SELECT
        COALESCE(
            jsonb_agg(
                jsonb_build_object(
                    'dish_id', d.id,
                    'name', d.name,
                    'quantity', ci.quantity,
                    'unit_price', d.price,
                    'subtotal', d.price::BIGINT * ci.quantity,
                    'veg_type', d.veg_type,
                    'jain_friendly', d.jain_friendly,
                    'allergens', d.allergens
                )
                ORDER BY ci.created_at, ci.id
            ),
            '[]'::JSONB
        ),
        COALESCE(
            SUM(d.price::BIGINT * ci.quantity), 0
        ),
        COALESCE(SUM(ci.quantity), 0)
    INTO v_items, v_total, v_quantity
    FROM public.cart_items ci
    JOIN public.dishes d
        ON d.id = ci.dish_id
    WHERE ci.cart_id = v_cart.id;

    RETURN jsonb_build_object(
        'cart_id', v_cart.id,
        'restaurant_id', v_cart.restaurant_id,
        'restaurant_name', (
            SELECT name
            FROM public.restaurants
            WHERE id = v_cart.restaurant_id
        ),
        'version', v_cart.version,
        'items', v_items,
        'total_quantity', v_quantity,
        'total_amount', v_total,
        'budget', v_profile.default_budget,
        'remaining_budget',
            v_profile.default_budget - v_total,
        'within_budget',
            v_total <= v_profile.default_budget
    );

END;
$$;


-- ==========================================
-- 3. ATOMIC CART MUTATIONS
-- ==========================================

CREATE OR REPLACE FUNCTION public.mutate_cart(
    p_user_id UUID,
    p_action TEXT,
    p_dish_id TEXT DEFAULT NULL,
    p_quantity INTEGER DEFAULT NULL
)
RETURNS JSONB
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
    v_profile public.profiles%ROWTYPE;
    v_cart public.carts%ROWTYPE;
    v_dish public.dishes%ROWTYPE;
    v_restaurant public.restaurants%ROWTYPE;

    v_existing_quantity INTEGER;
    v_new_quantity INTEGER;
    v_total BIGINT;

BEGIN

    IF p_action IS NULL OR p_action NOT IN (
        'add', 'update', 'remove', 'clear'
    ) THEN
        RAISE EXCEPTION 'INVALID_ACTION';
    END IF;

    -- Serialize cart changes for this user
    SELECT *
    INTO v_profile
    FROM public.profiles
    WHERE id = p_user_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'PROFILE_NOT_FOUND';
    END IF;

    SELECT *
    INTO v_cart
    FROM public.carts
    WHERE user_id = p_user_id
    FOR UPDATE;

    -- Clear cart
    IF p_action = 'clear' THEN

        DELETE FROM public.carts
        WHERE user_id = p_user_id;

        RETURN public.get_cart_snapshot(p_user_id);

    END IF;

    -- Remove dish
    IF p_action = 'remove' THEN

        DELETE FROM public.cart_items
        WHERE cart_id = v_cart.id
        AND dish_id = p_dish_id;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'CART_ITEM_NOT_FOUND';
        END IF;

    ELSE

        -- Validate quantity
        IF p_quantity IS NULL
        OR p_quantity NOT BETWEEN 1 AND 99 THEN
            RAISE EXCEPTION 'INVALID_QUANTITY';
        END IF;

        -- Validate delivery location
        IF v_profile.city IS NULL
        OR v_profile.lat IS NULL
        OR v_profile.lng IS NULL THEN
            RAISE EXCEPTION 'LOCATION_REQUIRED';
        END IF;

        -- Find requested dish
        SELECT *
        INTO v_dish
        FROM public.dishes
        WHERE id = p_dish_id;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'DISH_NOT_FOUND';
        END IF;

        SELECT *
        INTO v_restaurant
        FROM public.restaurants
        WHERE id = v_dish.restaurant_id;

        IF v_restaurant.city <> v_profile.city THEN
            RAISE EXCEPTION 'RESTAURANT_CITY_MISMATCH';
        END IF;

        -- Prevent mixing restaurants
        IF v_cart.id IS NOT NULL
        AND v_cart.restaurant_id <> v_dish.restaurant_id THEN
            RAISE EXCEPTION 'RESTAURANT_CONFLICT';
        END IF;

        SELECT quantity
        INTO v_existing_quantity
        FROM public.cart_items
        WHERE cart_id = v_cart.id
        AND dish_id = p_dish_id;

        IF p_action = 'update'
        AND v_existing_quantity IS NULL THEN
            RAISE EXCEPTION 'CART_ITEM_NOT_FOUND';
        END IF;

        IF p_action = 'add' THEN

            v_new_quantity :=
                COALESCE(v_existing_quantity, 0)
                + p_quantity;

        ELSE

            v_new_quantity := p_quantity;

        END IF;

        IF v_new_quantity NOT BETWEEN 1 AND 99 THEN
            RAISE EXCEPTION 'INVALID_QUANTITY';
        END IF;

        -- Create cart if needed
        IF v_cart.id IS NULL THEN

            INSERT INTO public.carts (
                user_id,
                restaurant_id
            )
            VALUES (
                p_user_id,
                v_dish.restaurant_id
            )
            RETURNING * INTO v_cart;

        END IF;

        -- Insert or update item
        INSERT INTO public.cart_items (
            cart_id,
            dish_id,
            quantity
        )
        VALUES (
            v_cart.id,
            p_dish_id,
            v_new_quantity
        )
        ON CONFLICT (cart_id, dish_id)
        DO UPDATE SET
            quantity = EXCLUDED.quantity;

        -- Always validate the full cart
        -- when adding or increasing quantity.
        -- Reductions remain possible for unsafe carts.

        IF p_action = 'add'
        OR v_new_quantity > v_existing_quantity THEN

            IF NOT v_restaurant.is_open THEN
                RAISE EXCEPTION 'RESTAURANT_CLOSED';
            END IF;

            -- Dietary validation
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

            -- Allergen validation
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
                AND public.normalize_food_allergen(
                    da.allergen
                ) = public.normalize_food_allergen(
                    ua.allergen
                )
            ) THEN
                RAISE EXCEPTION 'ALLERGEN_VIOLATION';
            END IF;

            -- Total budget validation
            SELECT COALESCE(
                SUM(d.price::BIGINT * ci.quantity), 0
            )
            INTO v_total
            FROM public.cart_items ci
            JOIN public.dishes d
                ON d.id = ci.dish_id
            WHERE ci.cart_id = v_cart.id;

            IF v_total > v_profile.default_budget THEN
                RAISE EXCEPTION 'BUDGET_EXCEEDED';
            END IF;

        END IF;

    END IF;

    -- Remove empty cart
    IF NOT EXISTS (
        SELECT 1
        FROM public.cart_items
        WHERE cart_id = v_cart.id
    ) THEN

        DELETE FROM public.carts
        WHERE id = v_cart.id;

    ELSE

        -- Invalidate previous order previews
        UPDATE public.carts
        SET version = version + 1
        WHERE id = v_cart.id;

    END IF;

    RETURN public.get_cart_snapshot(p_user_id);

END;
$$;


-- ==========================================
-- 4. RESTRICT RPC ACCESS
-- ==========================================

REVOKE ALL ON FUNCTION
    public.normalize_food_allergen(TEXT)
FROM PUBLIC, anon, authenticated;

REVOKE ALL ON FUNCTION
    public.get_cart_snapshot(UUID)
FROM PUBLIC, anon, authenticated;

REVOKE ALL ON FUNCTION
    public.mutate_cart(UUID, TEXT, TEXT, INTEGER)
FROM PUBLIC, anon, authenticated;


GRANT EXECUTE ON FUNCTION
    public.normalize_food_allergen(TEXT)
TO service_role;

GRANT EXECUTE ON FUNCTION
    public.get_cart_snapshot(UUID)
TO service_role;

GRANT EXECUTE ON FUNCTION
    public.mutate_cart(UUID, TEXT, TEXT, INTEGER)
TO service_role;

COMMIT;
