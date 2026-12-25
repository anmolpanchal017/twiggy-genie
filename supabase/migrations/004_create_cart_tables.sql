
BEGIN;

-- ==========================================
-- 1. CARTS TABLE
-- ==========================================

CREATE TABLE public.carts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL UNIQUE
        REFERENCES public.profiles(id)
        ON DELETE CASCADE,

    restaurant_id TEXT NOT NULL
        REFERENCES public.restaurants(id)
        ON DELETE RESTRICT,

    version BIGINT NOT NULL DEFAULT 1
        CHECK (version > 0),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ==========================================
-- 2. CART ITEMS TABLE
-- ==========================================

CREATE TABLE public.cart_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    cart_id UUID NOT NULL
        REFERENCES public.carts(id)
        ON DELETE CASCADE,

    dish_id TEXT NOT NULL
        REFERENCES public.dishes(id)
        ON DELETE RESTRICT,

    quantity INTEGER NOT NULL DEFAULT 1
        CHECK (quantity BETWEEN 1 AND 99),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT unique_cart_dish
        UNIQUE (cart_id, dish_id)
);


-- ==========================================
-- 3. INDEXES
-- ==========================================

CREATE INDEX idx_carts_restaurant
    ON public.carts(restaurant_id);

CREATE INDEX idx_cart_items_dish
    ON public.cart_items(dish_id);


-- ==========================================
-- 4. UPDATED AT TRIGGERS
-- ==========================================

CREATE TRIGGER carts_updated_at
BEFORE UPDATE ON public.carts
FOR EACH ROW
EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER cart_items_updated_at
BEFORE UPDATE ON public.cart_items
FOR EACH ROW
EXECUTE FUNCTION public.set_updated_at();


-- ==========================================
-- 5. ENABLE ROW LEVEL SECURITY
-- ==========================================

ALTER TABLE public.carts
    ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.cart_items
    ENABLE ROW LEVEL SECURITY;


-- ==========================================
-- 6. DATABASE PERMISSIONS
-- ==========================================

REVOKE ALL ON public.carts, public.cart_items
FROM anon, authenticated;

GRANT SELECT ON public.carts, public.cart_items
TO authenticated;

GRANT ALL ON public.carts, public.cart_items
TO service_role;


-- ==========================================
-- 7. CART ACCESS POLICY
-- ==========================================

CREATE POLICY "Users can read own cart"
ON public.carts
FOR SELECT
TO authenticated
USING (
    user_id = (SELECT auth.uid())
);


-- ==========================================
-- 8. CART ITEMS ACCESS POLICY
-- ==========================================

CREATE POLICY "Users can read own cart items"
ON public.cart_items
FOR SELECT
TO authenticated
USING (
    EXISTS (
        SELECT 1
        FROM public.carts
        WHERE carts.id = cart_items.cart_id
        AND carts.user_id = (SELECT auth.uid())
    )
);

COMMIT;
