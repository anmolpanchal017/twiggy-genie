BEGIN;
CREATE FUNCTION public.list_my_orders(p_user_id uuid)
RETURNS jsonb LANGUAGE sql STABLE SET search_path='' AS $$
 SELECT COALESCE(jsonb_agg(to_jsonb(t) ORDER BY t.created_at DESC),'[]'::jsonb)
 FROM (SELECT id AS order_id, restaurant_id,total_amount,status,created_at
 FROM public.orders WHERE user_id=p_user_id ORDER BY created_at DESC LIMIT 25) t;
$$;
REVOKE ALL ON FUNCTION public.list_my_orders(uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.list_my_orders(uuid) TO service_role;
COMMIT;
