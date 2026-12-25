BEGIN;

-- Keep historical orders safe from accidental confirmation cleanup.
ALTER TABLE public.orders DROP CONSTRAINT orders_confirmation_id_fkey,
  ADD CONSTRAINT orders_confirmation_id_fkey FOREIGN KEY (confirmation_id)
  REFERENCES public.order_confirmations(id) ON DELETE NO ACTION;
ALTER TABLE public.order_confirmations ADD COLUMN extra_challenge_id uuid;

-- Dataset uses tree_nut (singular). Preserve migration 005's other aliases.
CREATE OR REPLACE FUNCTION public.normalize_food_allergen(p_value text)
RETURNS text LANGUAGE sql IMMUTABLE SET search_path = '' AS $$
 SELECT CASE lower(btrim(p_value))
   WHEN 'peanuts' THEN 'peanut' WHEN 'groundnut' THEN 'peanut'
   WHEN 'groundnuts' THEN 'peanut' WHEN 'milk' THEN 'dairy'
   WHEN 'eggs' THEN 'egg' WHEN 'soya' THEN 'soy' WHEN 'soybean' THEN 'soy'
   WHEN 'tree nut' THEN 'tree_nut' WHEN 'tree nuts' THEN 'tree_nut'
   WHEN 'tree_nuts' THEN 'tree_nut' ELSE lower(btrim(p_value)) END;
$$;

CREATE FUNCTION public.place_order(
  p_user_id uuid, p_confirmation_id uuid, p_confirmed boolean,
  p_extra_challenge_id uuid DEFAULT NULL, p_extra_confirmed boolean DEFAULT false
) RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path = '' AS $$
DECLARE
  c public.order_confirmations%ROWTYPE;
  live public.order_confirmations%ROWTYPE;
  cart public.carts%ROWTYPE;
  check_preview jsonb;
  placed public.orders%ROWTYPE;
  ts timestamptz;
  eta integer;
BEGIN
  IF p_confirmed IS NOT TRUE THEN RAISE EXCEPTION 'CONSENT_REQUIRED'; END IF;

  -- Same lock order as cart mutations and preview. Serializes requests per user.
  PERFORM 1 FROM public.profiles WHERE id = p_user_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'PROFILE_NOT_FOUND'; END IF;
  SELECT * INTO cart FROM public.carts WHERE user_id = p_user_id FOR UPDATE;
  SELECT * INTO c FROM public.order_confirmations
    WHERE id = p_confirmation_id AND user_id = p_user_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'INVALID_CONFIRMATION'; END IF;
  IF c.consumed_at IS NOT NULL THEN RAISE EXCEPTION 'ALREADY_USED'; END IF;
  IF c.expires_at <= clock_timestamp() THEN RAISE EXCEPTION 'EXPIRED_CONFIRMATION'; END IF;
  IF cart.id IS DISTINCT FROM c.cart_id OR cart.version IS DISTINCT FROM c.cart_version
    THEN RAISE EXCEPTION 'STALE_PREVIEW'; END IF;

  -- Reuse 007's full validation and locks. The internal preview never leaves
  -- this transaction. Remove only this new unused row, never the original.
  check_preview := public.preview_order(p_user_id);
  DELETE FROM public.order_confirmations
    WHERE id = (check_preview->>'confirmation_id')::uuid AND user_id = p_user_id
      AND id <> c.id AND consumed_at IS NULL
    RETURNING * INTO STRICT live;
  IF live.snapshot IS DISTINCT FROM c.snapshot OR live.total_amount <> c.total_amount
    THEN RAISE EXCEPTION 'STALE_PREVIEW'; END IF;

  IF live.total_amount > 2000 THEN
    IF p_extra_challenge_id IS NULL AND p_extra_confirmed IS FALSE THEN
      UPDATE public.order_confirmations SET extra_challenge_id =
        COALESCE(extra_challenge_id, gen_random_uuid())
        WHERE id = c.id RETURNING * INTO c;
      RETURN jsonb_build_object('status','EXTRA_CONFIRMATION_REQUIRED',
        'confirmation_id',c.id,'extra_challenge_id',c.extra_challenge_id,
        'total_amount',c.total_amount,'expires_at',c.expires_at,
        'message','Total exceeds INR 2000. Ask for a second explicit approval.');
    END IF;
    IF c.extra_challenge_id IS NULL OR p_extra_confirmed IS NOT TRUE
       OR p_extra_challenge_id IS DISTINCT FROM c.extra_challenge_id
      THEN RAISE EXCEPTION 'EXTRA_APPROVAL_INVALID'; END IF;
  ELSIF p_extra_challenge_id IS NOT NULL OR p_extra_confirmed IS TRUE THEN
    RAISE EXCEPTION 'EXTRA_APPROVAL_INVALID';
  END IF;

  ts := clock_timestamp();
  UPDATE public.order_confirmations SET consumed_at = ts,
    extra_confirmed_at = CASE WHEN live.total_amount > 2000 THEN ts END
    WHERE id = c.id AND consumed_at IS NULL AND expires_at > ts;
  IF NOT FOUND THEN RAISE EXCEPTION 'EXPIRED_CONFIRMATION'; END IF;

  eta := (live.snapshot->>'eta_minutes')::integer;
  INSERT INTO public.orders(user_id,restaurant_id,confirmation_id,total_amount,
    delivery_address,city,delivery_lat,delivery_lng,eta_minutes,estimated_delivery_at,
    created_at,updated_at)
  VALUES (p_user_id,cart.restaurant_id,c.id,live.total_amount,
    live.snapshot #>> '{profile,address}',live.snapshot #>> '{profile,city}',
    (live.snapshot #>> '{profile,lat}')::float8,(live.snapshot #>> '{profile,lng}')::float8,
    eta, ts + make_interval(mins => eta),ts,ts) RETURNING * INTO placed;

  INSERT INTO public.order_items(order_id,dish_id,dish_name,quantity,unit_price,veg_type,allergens)
  SELECT placed.id,d.id,d.name,i.quantity,d.price,d.veg_type,d.allergens
    FROM public.cart_items i JOIN public.dishes d ON d.id=i.dish_id
    WHERE i.cart_id=cart.id;
  IF (SELECT sum(subtotal) FROM public.order_items WHERE order_id=placed.id)
      IS DISTINCT FROM placed.total_amount THEN RAISE EXCEPTION 'STALE_PREVIEW'; END IF;
  INSERT INTO public.order_status_history(order_id,status,message,created_at)
    VALUES(placed.id,'PLACED','Order placed',ts);
  DELETE FROM public.carts WHERE id=cart.id AND user_id=p_user_id AND version=c.cart_version;
  IF NOT FOUND THEN RAISE EXCEPTION 'STALE_PREVIEW'; END IF;
  RETURN jsonb_build_object('order_id',placed.id,'status',placed.status,
    'total_amount',placed.total_amount,'eta_minutes',eta,
    'estimated_delivery_at',placed.estimated_delivery_at);
END;
$$;
REVOKE ALL ON FUNCTION public.place_order(uuid,uuid,boolean,uuid,boolean)
  FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.place_order(uuid,uuid,boolean,uuid,boolean) TO service_role;
COMMIT;
