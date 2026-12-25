
BEGIN;

-- ==========================================
-- 1. ORDER CONFIRMATIONS
-- ==========================================

CREATE TABLE public.order_confirmations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES public.profiles(id)
        ON DELETE CASCADE,

    cart_id UUID NOT NULL,

    cart_version BIGINT NOT NULL
        CHECK (cart_version > 0),

    snapshot JSONB NOT NULL,

    total_amount BIGINT NOT NULL
        CHECK (total_amount > 0),

    requires_extra_confirmation BOOLEAN
        NOT NULL DEFAULT FALSE,

    extra_confirmed_at TIMESTAMPTZ,

    expires_at TIMESTAMPTZ NOT NULL
        DEFAULT (NOW() + INTERVAL '5 minutes'),

    consumed_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CHECK (expires_at > created_at)
);


-- ==========================================
-- 2. ORDERS TABLE
-- ==========================================

CREATE TABLE public.orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES public.profiles(id)
        ON DELETE CASCADE,

    restaurant_id TEXT NOT NULL
        REFERENCES public.restaurants(id)
        ON DELETE RESTRICT,

    confirmation_id UUID NOT NULL UNIQUE
        REFERENCES public.order_confirmations(id)
        ON DELETE CASCADE,

    status TEXT NOT NULL DEFAULT 'PLACED'
        CHECK (status IN (
            'PLACED',
            'ACCEPTED',
            'PREPARING',
            'OUT_FOR_DELIVERY',
            'DELIVERED',
            'CANCELLED'
        )),

    total_amount BIGINT NOT NULL
        CHECK (total_amount > 0),

    delivery_address TEXT NOT NULL,

    city TEXT NOT NULL,

    delivery_lat DOUBLE PRECISION NOT NULL
        CHECK (delivery_lat BETWEEN -90 AND 90),

    delivery_lng DOUBLE PRECISION NOT NULL
        CHECK (delivery_lng BETWEEN -180 AND 180),

    eta_minutes INTEGER NOT NULL
        CHECK (eta_minutes > 0),

    estimated_delivery_at TIMESTAMPTZ NOT NULL,

    cancelled_at TIMESTAMPTZ,

    cancellation_reason TEXT,

    delivered_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ==========================================
-- 3. ORDER ITEMS TABLE
-- ==========================================

CREATE TABLE public.order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    order_id UUID NOT NULL
        REFERENCES public.orders(id)
        ON DELETE CASCADE,

    dish_id TEXT NOT NULL
        REFERENCES public.dishes(id)
        ON DELETE RESTRICT,

    dish_name TEXT NOT NULL,

    quantity INTEGER NOT NULL
        CHECK (quantity BETWEEN 1 AND 99),

    unit_price INTEGER NOT NULL
        CHECK (unit_price > 0),

    subtotal BIGINT GENERATED ALWAYS AS (
        quantity::BIGINT * unit_price
    ) STORED,

    veg_type TEXT NOT NULL,

    allergens TEXT[] NOT NULL DEFAULT '{}',

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (order_id, dish_id)
);


-- ==========================================
-- 4. ORDER STATUS HISTORY
-- ==========================================

CREATE TABLE public.order_status_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    order_id UUID NOT NULL
        REFERENCES public.orders(id)
        ON DELETE CASCADE,

    status TEXT NOT NULL
        CHECK (status IN (
            'PLACED',
            'ACCEPTED',
            'PREPARING',
            'OUT_FOR_DELIVERY',
            'DELIVERED',
            'CANCELLED'
        )),

    message TEXT NOT NULL DEFAULT '',

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ==========================================
-- 5. INDEXES
-- ==========================================

CREATE INDEX idx_confirmations_user
    ON public.order_confirmations(user_id);

CREATE INDEX idx_confirmations_expiry
    ON public.order_confirmations(expires_at);

CREATE INDEX idx_orders_user_created
    ON public.orders(user_id, created_at DESC);

CREATE INDEX idx_orders_status
    ON public.orders(status);

CREATE INDEX idx_orders_restaurant
    ON public.orders(restaurant_id);

CREATE INDEX idx_order_items_dish
    ON public.order_items(dish_id);

CREATE INDEX idx_order_history
    ON public.order_status_history(
        order_id, created_at
    );


-- ==========================================
-- 6. UPDATED AT TRIGGER
-- ==========================================

CREATE TRIGGER orders_updated_at
BEFORE UPDATE ON public.orders
FOR EACH ROW
EXECUTE FUNCTION public.set_updated_at();


-- ==========================================
-- 7. ENABLE ROW LEVEL SECURITY
-- ==========================================

ALTER TABLE public.order_confirmations
    ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.orders
    ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.order_items
    ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.order_status_history
    ENABLE ROW LEVEL SECURITY;


-- ==========================================
-- 8. DATABASE PERMISSIONS
-- ==========================================

REVOKE ALL ON
    public.order_confirmations,
    public.orders,
    public.order_items,
    public.order_status_history
FROM anon, authenticated;

GRANT SELECT ON
    public.orders,
    public.order_items,
    public.order_status_history
TO authenticated;

GRANT ALL ON
    public.order_confirmations,
    public.orders,
    public.order_items,
    public.order_status_history
TO service_role;


-- ==========================================
-- 9. RLS POLICIES
-- ==========================================

CREATE POLICY "Users can read own orders"
ON public.orders
FOR SELECT
TO authenticated
USING (
    user_id = (SELECT auth.uid())
);


CREATE POLICY "Users can read own order items"
ON public.order_items
FOR SELECT
TO authenticated
USING (
    EXISTS (
        SELECT 1
        FROM public.orders o
        WHERE o.id = order_items.order_id
        AND o.user_id = (SELECT auth.uid())
    )
);


CREATE POLICY "Users can read own order history"
ON public.order_status_history
FOR SELECT
TO authenticated
USING (
    EXISTS (
        SELECT 1
        FROM public.orders o
        WHERE o.id = order_status_history.order_id
        AND o.user_id = (SELECT auth.uid())
    )
);

COMMIT;
