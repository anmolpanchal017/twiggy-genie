BEGIN;
-- One row lock serializes cancellation and tracking. Backfill missed events on read.
CREATE FUNCTION public.order_progress(p_user_id uuid, p_order_id uuid, p_cancel text DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE
 o public.orders%ROWTYPE;
 event record;
 ts timestamptz;
BEGIN
 SELECT * INTO o FROM public.orders WHERE id=p_order_id AND user_id=p_user_id FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'ORDER_NOT_FOUND'; END IF;
 ts := clock_timestamp();
 IF o.status NOT IN ('CANCELLED','DELIVERED') THEN
   FOR event IN SELECT * FROM (VALUES
     (30,'PLACED','ACCEPTED','Restaurant accepted the order'),
     (60,'ACCEPTED','PREPARING','Kitchen started cooking'),
     (120,'PREPARING','OUT_FOR_DELIVERY','On the way'),
     (180,'OUT_FOR_DELIVERY','DELIVERED','Delivered')
   ) AS schedule(seconds,prior,stage,msg) ORDER BY seconds LOOP
     IF o.status=event.prior AND ts>=o.created_at+make_interval(secs=>event.seconds) THEN
       o.status:=event.stage;
       INSERT INTO public.order_status_history(order_id,status,message,created_at)
       VALUES(o.id,o.status,event.msg,o.created_at+make_interval(secs=>event.seconds));
     END IF;
   END LOOP;
   UPDATE public.orders SET status=o.status,
     delivered_at=CASE WHEN o.status='DELIVERED' THEN o.created_at+interval '180 seconds' END
     WHERE id=o.id AND status<>o.status;
 END IF;
 IF p_cancel IS NOT NULL AND o.status<>'CANCELLED' THEN
   IF o.status NOT IN ('PLACED','ACCEPTED') THEN
     RETURN jsonb_build_object('error','CANCELLATION_NOT_ALLOWED');
   END IF;
   UPDATE public.orders SET status='CANCELLED',cancelled_at=ts,cancellation_reason=left(p_cancel,250)
    WHERE id=o.id;
   INSERT INTO public.order_status_history(order_id,status,message,created_at)
     VALUES(o.id,'CANCELLED','Cancelled by user',ts);
 END IF;
 RETURN (SELECT jsonb_build_object(
   'order_id',a.id,'restaurant_id',a.restaurant_id,'restaurant_name',r.name,
   'status',a.status,'total_amount',a.total_amount,'eta_minutes',a.eta_minutes,
   'estimated_delivery_at',a.estimated_delivery_at,'created_at',a.created_at,
   'delivered_at',a.delivered_at,'cancelled_at',a.cancelled_at,
   'can_cancel',a.status IN ('PLACED','ACCEPTED'),
   'items',(SELECT jsonb_agg(jsonb_build_object('dish_id',dish_id,'name',dish_name,
      'quantity',quantity,'subtotal',subtotal) ORDER BY dish_id) FROM public.order_items WHERE order_id=a.id),
   'history',(SELECT jsonb_agg(jsonb_build_object('status',status,'message',message,
      'created_at',created_at) ORDER BY created_at,id) FROM public.order_status_history WHERE order_id=a.id))
   FROM public.orders a JOIN public.restaurants r ON r.id=a.restaurant_id WHERE a.id=o.id);
END;
$$;
REVOKE ALL ON FUNCTION public.order_progress(uuid,uuid,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.order_progress(uuid,uuid,text) TO service_role;
COMMIT;
