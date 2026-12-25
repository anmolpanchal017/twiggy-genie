# Twiggy Genie • Phase 11

Use a development Supabase project with migrations 001–007 as in the walkthrough.
Copy the new files preserving relative paths. Run 008 once in Supabase SQL Editor.
It expects the original orders_confirmation_id_fkey from 006 and changes its delete
action so confirmation cleanup cannot cascade into order history.

In backend/app/main.py add this import and registration after app is created.

```python
from backend.app.api.routes.checkout import router as checkout_router
app.include_router(checkout_router)
```

In backend/app/core/food_rules.py replace both existing tree nut entries with these
three lines inside ALLERGEN_ALIASES. SQL 008 applies the same change to the database.

```python
    "tree nuts": "tree_nut",
    "tree nut": "tree_nut",
    "tree_nuts": "tree_nut",
```

Start the API with EVAL_ENABLED=true in development. In PowerShell run

```powershell
$env:TWIGGY_CHECKOUT_TEST="1"
uv run python -m pytest tests/test_checkout_live.py -q --tb=short
Remove-Item Env:TWIGGY_CHECKOUT_TEST
```

These tests create four fresh accounts and three simulated orders on a successful
run. They assume the original D0757 price of INR 124 and R031 open in Bengaluru.
For expiry testing create another preview and wait past expires_at without
editing its cart. The first placement attempt must return 410. Check that the
cart is unchanged. Use the following SQL to inspect recent orders.

```sql
SELECT o.id, o.total_amount, c.consumed_at, c.extra_confirmed_at,
 (SELECT sum(i.subtotal) FROM public.order_items i WHERE i.order_id=o.id) AS item_sum,
 (SELECT count(*) FROM public.order_status_history h
  WHERE h.order_id=o.id AND h.status='PLACED') AS placed_events
FROM public.orders o JOIN public.order_confirmations c ON c.id=o.confirmation_id
ORDER BY o.created_at DESC LIMIT 5;
```

Check item_sum equals total_amount, placed_events equals 1, consumed_at is set.
The second timestamp should be set only above INR 2000.

## Contract

POST /api/orders/place with confirmation_id from preview and confirmed=true.
201 means placed. 202 means stop, show total, and ask again. Only after a
separate yes send the same body plus extra_confirmed=true and extra_challenge_id
from the 202 response. Never auto-retry a 202. Expiry remains the original five
minutes. The client asserts consent. These fields cannot prove that a human
said yes. Genie must gate calls on separate user turns and discard stale IDs.
A lost response may still mean the transaction committed. Check order history
before attempting another purchase.

Migration 008 runs 007 inside the same transaction to revalidate and compare
the full snapshot. Its temporary confirmation is deleted before commit.
This assumes 007 creates no external side effects. If adding notifications,
extract a shared validation function first. Profile edits invalidate the preview
even when values are changed back because updated_at is included.
