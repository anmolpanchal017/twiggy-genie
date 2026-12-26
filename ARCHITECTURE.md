# Architecture

```mermaid
flowchart TD
  W[Next.js web UI] --> P[Same-origin Next.js proxy]
  P --> F
  P --> A[FastAPI Genie chat]
  A --> K[Optional search hints and opt-in transcription]
  S[Optional Streamlit client] --> C
  A --> C[Official MCP client]
  B[External MCP clients] --> D["/mcp"]
  C --> D
  D --> E[Bearer verification]
  F[REST API] --> E
  E --> G[Shared commerce services]
  G --> H[PostgreSQL RPC]
  H --> I[Supabase database]
  E --> J[Supabase Auth]
```

The optional local rehearsal adapter replaces Supabase network access with an isolated, real PostgreSQL server, minimal Auth and query adapters. Normal mode still uses the installed Supabase SDK. No SQLite or fake success responses are used for checkout.

## Production routing

[Next.js on Vercel](https://twiggy-genie-anmol.vercel.app/) serves the UI from the `web` directory. Its server reads `TWIGGY_API_URL` and forwards requests to [FastAPI on Render](https://twiggy-genie-api-2bah.onrender.com/health). Render runs the root Dockerfile with a single Uvicorn process listening on `PORT`. The API calls its own MCP endpoint over loopback. A restart clears active conversations. Supabase retains profiles, carts and orders.

Browser sessions use an HttpOnly cookie. External clients call `POST /api/eval/token` without the UI header and receive a JSON token. The web proxy forwards bearer and MCP session headers to `/mcp` without forwarding browser cookies. An external client can also connect directly to the Render API. Keep each session on its original host. Supabase credentials and optional model keys stay on Render.

## Data model

The [12 SQL migrations](supabase/migrations) define the schema and privileged functions. The relationships below show how data is owned.

| Tables | Relationship and purpose |
|---|---|
| auth.users, profiles | One profile per authenticated user holds delivery location, diet, exclusions and budget. |
| restaurants, dishes | One restaurant has many dishes. Dish records supply price, preparation time and dietary tags. |
| carts, cart_items | At most one active cart per profile. A cart belongs to one restaurant and has one line per dish. |
| order_confirmations | Time-limited snapshots bind checkout to user, cart version, items, delivery and approval state. |
| orders, order_items, order_status_history | A profile owns many orders. Each stores purchased lines and lifecycle events. |
| food_groups, group_picks | A host shares a draft linked to a cart version. Participants contribute per-dish quantities before host import. |

## Trade-offs

- A deterministic planner keeps approval decisions inspectable. Unfamiliar phrasing can require a clarification.
- Process-local chat memory simplifies the demo but limits multi-worker deployment. Cart and order data persist in Postgres.
- A read-driven simulator avoids a background worker. Consumers see updated status on the next read or stream tick.
- Narrow catalogue responses reduce exposure to injected instructions but limit descriptive recommendations.

## Transaction and trust boundaries

- Read paths use the caller's token and profile; business-sensitive writes are service-role-only RPCs, called with an authenticated ID extracted server-side.
- Cart mutations lock the user/profile and cart. Version is incremented on changes. No price, user ID or allergen metadata is accepted from a tool caller. Single-restaurant cart.
- Preview captures the cart plus profile and computed ETA. Placement checks expiration, ownership, version, full snapshot equality and current dietary/budget restrictions inside a single transaction. Confirmation is consumed atomically with creating order and items and deleting cart. Simultaneous replay cannot duplicate an order.
- Additional approval challenge exists for amount > ₹2,000. The database cannot independently prove that an external assistant heard the human say yes; the web agent requires separate explicit turns.
- Restaurant descriptions are deliberately omitted from catalogue responses. Allergen normalization covers actual dataset values and common aliases. Food allergy claims are limited to supplied dataset tags, not real-world cross-contact guarantees.
- Haversine distance at 20 km/h + maximum prep minutes provides simulated ETA. The status simulator is accelerated (30/60/120/180 sec) and catches up missed stages on tracking/cancel calls, serialized under an order row lock. The browser opens an authenticated SSE stream at /api/web/orders/{order_id}/events through the same-origin proxy. FastAPI verifies ownership before opening the stream, checks progress every five seconds and sends a status change or heartbeat. Terminal states close the stream. The browser falls back to five-second tracking requests on connection failure. No separate scheduler is required.
- User profile is an explicit source of constraints; one-off chat requests apply additional filters. Conversation state is retained in the web session and lost on refresh/login reset. A profile update invalidates outstanding checkout. The signed-in order list supplies a recent ID. The planner reads it via track_order and checks get_menu before offering repeat dishes. No separate preference database is maintained. Time-of-day suggestions use IST. Weather is not used.
- LLM provider is optional, confined to typed read-only search hints. The model receives search text, never the bearer token or backend order authority. Voice sends audio only on request to the configured Groq service, then requires transcript review. Browser speech synthesis handles playback. For deterministic commands local rules manage multi-turn edits and clarification. Text streamed to the interface is generated from completed tool results; no model token streaming is claimed.
- A service role credential bypasses RLS; keep it private. Local demo auth is only for development. Hosted checks used isolated evaluation identities. Regular email verification depends on the Supabase project settings.


## Browser boundary

The Next.js /mcp handler forwards the explicit bearer and MCP protocol headers to the configured FastAPI origin. It does not forward browser cookies. The /api/eval/token handler preserves the external JSON token contract and uses the cookie proxy only for the web app’s marked requests. Both paths use the same FastAPI evaluation gate and quota.


The Next.js server forwards the session as a bearer header from an HttpOnly cookie. Browser mutations require a custom request header. The guest browse routes only return allowlisted catalogue fields through the same filtering code and accept a city instead of a user ID. The chat endpoint keys state by authenticated user ID plus conversation UUID, rejects concurrent turns for that key and streams tool activity and formatted replies as NDJSON. Its bounded memory cache is process-local. Use a shared state store and per-thread locks before scaling to multiple API workers. The microphone sends a bounded WAV to the API and requires transcript review. Audio playback uses the browser speech service. Public deployments should apply gateway request-size limits and quotas for paid inference, voice and test account provisioning.


## Shared picks and history

The Next.js invite uses a random UUID in a URL fragment. The client removes the fragment and keeps a sessionStorage shortcut. POST /api/groups binds the actor to the verified bearer identity. An authenticated invite holder in the same city can read anonymous pick lines and edit their own selections. The service-only food_group function locks the group, profiles and host cart, checks expiry, cart version and proposal revision, and rechecks diet, allergens, restaurant and budgets. Picks are separate from cart items. Only the host can import through mutate_cart or close the group. After import, the updated cart still requires the ordinary preview and checkout protocol. Expired rows cannot be joined and are pruned on group creation.

The service-only frequent_dishes query aggregates non-cancelled order history for the authenticated account. Genie refreshes each relevant menu over MCP before offering a repeat. No invite grants access to this history. Browser speech retry is opt-in and puts the transcript into the editable composer.


## Conversational search

The catalogue applies dish categories before truncating restaurant matches. Genie keeps a finite, per-thread pool of matching dish names, the active page, seen IDs, search arguments and cart version. Paging reads that pool. Narrowing usually reissues search_restaurants, while curated meal and fallback lists are filtered locally. A changed profile clears the thread and a stale cart blocks numbered selection. The browser receives the current cards and a has_more flag. Neither pagination nor comparison can authorize checkout. The fallback parser covers known aliases and phrasing, with no guarantee for unrestricted natural language.
