BEGIN;
-- A signed-in invitee can suggest dishes. Only the host can import them.
CREATE TABLE public.food_groups (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  host uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  cart uuid NOT NULL REFERENCES public.carts(id) ON DELETE CASCADE,
  cart_version bigint NOT NULL,
  revision integer NOT NULL DEFAULT 0,
  expires timestamptz NOT NULL DEFAULT now()+interval '30 minutes',
  UNIQUE(host)
);
CREATE TABLE public.group_picks (
  room uuid REFERENCES public.food_groups(id) ON DELETE CASCADE,
  member uuid REFERENCES public.profiles(id) ON DELETE CASCADE,
  dish text REFERENCES public.dishes(id),
  qty integer NOT NULL CHECK(qty BETWEEN 1 AND 20),
  PRIMARY KEY(room,member,dish)
);
ALTER TABLE public.food_groups ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.group_picks ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.food_groups,public.group_picks FROM PUBLIC,anon,authenticated;

CREATE FUNCTION public.group_allowed(p public.profiles,d public.dishes)
RETURNS boolean LANGUAGE sql STABLE SET search_path='' AS $$
 SELECT CASE p.diet WHEN 'veg' THEN d.veg_type='veg'
   WHEN 'jain' THEN d.veg_type='veg' AND d.jain_friendly
   WHEN 'eggetarian' THEN d.veg_type IN ('veg','egg')
   WHEN 'nonveg' THEN true ELSE false END
 AND NOT EXISTS (SELECT FROM unnest(d.allergens) x CROSS JOIN unnest(p.allergens) y
     WHERE public.normalize_food_allergen(x)=public.normalize_food_allergen(y))
$$;
REVOKE ALL ON FUNCTION public.group_allowed(public.profiles,public.dishes) FROM PUBLIC,anon,authenticated;

CREATE FUNCTION public.food_group(p_user uuid,p_action text,p_room uuid DEFAULT NULL,
 p_dish text DEFAULT NULL,p_qty integer DEFAULT NULL,p_revision integer DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE
 g public.food_groups; c public.carts; h public.profiles; m public.profiles;
 r public.restaurants; line record; subtotal bigint; picks bigint; menu jsonb; entries jsonb;
BEGIN
 IF p_action='create' THEN
   DELETE FROM public.food_groups WHERE expires<=now() OR host=p_user;
   SELECT * INTO c FROM public.carts WHERE user_id=p_user FOR UPDATE;
   IF NOT FOUND THEN RAISE EXCEPTION 'EMPTY_CART'; END IF;
   INSERT INTO public.food_groups(host,cart,cart_version) VALUES(p_user,c.id,c.version) RETURNING * INTO g;
 ELSE
   SELECT * INTO g FROM public.food_groups WHERE id=p_room AND expires>now() FOR UPDATE;
   IF NOT FOUND THEN RAISE EXCEPTION 'GROUP_GONE'; END IF;
 END IF;
 IF p_action IN ('import','close') AND g.host<>p_user THEN RAISE EXCEPTION 'HOST_ONLY'; END IF;
 IF p_action='close' THEN
   DELETE FROM public.food_groups WHERE id=g.id;
   RETURN '{"closed":true}'::jsonb;
 END IF;
 PERFORM 1 FROM public.profiles WHERE id IN (g.host,p_user)
    OR id IN (SELECT member FROM public.group_picks WHERE room=g.id) ORDER BY id FOR UPDATE;
 SELECT * INTO h FROM public.profiles WHERE id=g.host;
 SELECT * INTO m FROM public.profiles WHERE id=p_user;
 SELECT * INTO c FROM public.carts WHERE id=g.cart AND user_id=g.host FOR UPDATE;
 IF NOT FOUND OR c.version<>g.cart_version THEN RAISE EXCEPTION 'CART_CHANGED'; END IF;
 SELECT * INTO r FROM public.restaurants WHERE id=c.restaurant_id;
 IF NOT r.is_open OR r.city IS DISTINCT FROM h.city THEN RAISE EXCEPTION 'RESTAURANT_CLOSED'; END IF;
 IF m.city IS DISTINCT FROM r.city THEN RAISE EXCEPTION 'CITY_REQUIRED'; END IF;
 IF p_action IN ('set','import') AND p_revision IS DISTINCT FROM g.revision THEN
   RAISE EXCEPTION 'GROUP_CHANGED';
 END IF;
 IF p_action='set' THEN
   IF p_qty=0 THEN
     DELETE FROM public.group_picks WHERE room=g.id AND member=p_user AND dish=p_dish;
   ELSE
     IF NOT EXISTS (SELECT FROM public.dishes d WHERE d.id=p_dish AND d.restaurant_id=r.id
       AND public.group_allowed(m,d) AND public.group_allowed(h,d)) THEN RAISE EXCEPTION 'UNSAFE_PICK'; END IF;
     INSERT INTO public.group_picks VALUES(g.id,p_user,p_dish,p_qty)
     ON CONFLICT(room,member,dish) DO UPDATE SET qty=excluded.qty;
   END IF;
   UPDATE public.food_groups SET revision=revision+1 WHERE id=g.id RETURNING * INTO g;
 END IF;
 SELECT coalesce(sum(i.quantity*d.price),0) INTO subtotal FROM public.cart_items i
   JOIN public.dishes d ON d.id=i.dish_id WHERE i.cart_id=c.id;
 SELECT coalesce(sum(i.qty*d.price),0) INTO picks FROM public.group_picks i
   JOIN public.dishes d ON d.id=i.dish WHERE i.room=g.id;
 IF p_action IN ('import','set') AND (p_action='import' OR p_qty>0) THEN
   IF picks+subtotal>h.default_budget THEN RAISE EXCEPTION 'BUDGET_EXCEEDED'; END IF;
   IF EXISTS (SELECT FROM public.group_picks i JOIN public.profiles u ON i.member=u.id
     JOIN public.dishes d ON d.id=i.dish WHERE i.room=g.id
     AND (NOT public.group_allowed(u,d) OR NOT public.group_allowed(h,d) OR u.city IS DISTINCT FROM r.city))
     THEN RAISE EXCEPTION 'UNSAFE_PICK'; END IF;
   IF EXISTS (SELECT FROM public.group_picks i JOIN public.dishes d ON d.id=i.dish
     JOIN public.profiles u ON u.id=i.member WHERE i.room=g.id GROUP BY u.id
     HAVING sum(i.qty*d.price)>u.default_budget) THEN RAISE EXCEPTION 'BUDGET_EXCEEDED'; END IF;
 END IF;
 IF p_action='import' THEN
   IF picks=0 THEN RAISE EXCEPTION 'NO_PICKS'; END IF;
   FOR line IN SELECT dish,sum(qty)::integer AS n FROM public.group_picks WHERE room=g.id GROUP BY dish LOOP
     PERFORM public.mutate_cart(g.host,'add',line.dish,line.n);
   END LOOP;
   DELETE FROM public.food_groups WHERE id=g.id;
   RETURN '{"imported":true}'::jsonb;
 END IF;
 SELECT coalesce(jsonb_agg(jsonb_build_object('id',d.id,'name',d.name,'price',d.price,
   'allergens',d.allergens,'veg_type',d.veg_type,'qty',coalesce(i.qty,0)) ORDER BY d.price,d.id),'[]') INTO menu
 FROM public.dishes d LEFT JOIN public.group_picks i ON i.room=g.id AND i.member=p_user AND i.dish=d.id
 WHERE d.restaurant_id=r.id AND public.group_allowed(h,d) AND public.group_allowed(m,d);
 SELECT coalesce(jsonb_agg(jsonb_build_object('id',d.id,'name',d.name,'qty',i.qty,
   'mine',i.member=p_user,'amount',d.price*i.qty) ORDER BY d.id,i.member),'[]') INTO entries
 FROM public.group_picks i JOIN public.dishes d ON d.id=i.dish WHERE i.room=g.id;
 RETURN jsonb_build_object('room',g.id,'host',g.host=p_user,'revision',g.revision,
   'restaurant',r.name,'expires',g.expires,'menu',menu,'entries',entries,'extra',picks,
   'total',CASE WHEN g.host=p_user THEN subtotal+picks END);
END $$;
REVOKE ALL ON FUNCTION public.food_group(uuid,text,uuid,text,integer,integer) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.food_group(uuid,text,uuid,text,integer,integer) TO service_role;

CREATE FUNCTION public.frequent_dishes(p_user uuid) RETURNS jsonb LANGUAGE sql STABLE
 SECURITY DEFINER SET search_path='' AS $$
 SELECT coalesce(jsonb_agg(to_jsonb(t) ORDER BY t.times DESC,t.latest DESC,t.dish_id),'[]') FROM (
 SELECT o.restaurant_id,i.dish_id,count(*) AS times,max(o.created_at) AS latest
 FROM (SELECT * FROM public.orders WHERE user_id=p_user AND status<>'CANCELLED'
       ORDER BY created_at DESC LIMIT 25) o
 JOIN public.order_items i ON o.id=i.order_id JOIN public.dishes d ON d.id=i.dish_id
 JOIN public.restaurants r ON r.id=o.restaurant_id JOIN public.profiles p ON p.id=p_user
 WHERE r.is_open AND p.city=r.city AND public.group_allowed(p,d) AND d.price<=p.default_budget
 GROUP BY o.restaurant_id,i.dish_id ORDER BY times DESC,latest DESC,i.dish_id LIMIT 5) t;
$$;
REVOKE ALL ON FUNCTION public.frequent_dishes(uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.frequent_dishes(uuid) TO service_role;
COMMIT;
