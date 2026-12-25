BEGIN;
CREATE FUNCTION public.swap_dish(p_user_id uuid,p_old text,p_new text,p_quantity int)
RETURNS jsonb LANGUAGE plpgsql SET search_path='' AS $$
BEGIN
 PERFORM public.mutate_cart(p_user_id,'remove',p_old,NULL);
 RETURN public.mutate_cart(p_user_id,'add',p_new,p_quantity);
END;
$$;
REVOKE ALL ON FUNCTION public.swap_dish(uuid,text,text,int) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.swap_dish(uuid,text,text,int) TO service_role;
COMMIT;
