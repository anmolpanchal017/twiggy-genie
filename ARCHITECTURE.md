# Architecture

```mermaid
flowchart TD
  A[Streamlit Genie] --> K[Optional search hints and opt-in transcription]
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

## Transaction and trust boundaries

- Read paths use the caller's token and profile; business-sensitive writes are service-role-only RPCs, called with an authenticated ID extracted server-side.
- Cart mutations lock the user/profile and cart. Version is incremented on changes. No price, user ID or allergen metadata is accepted from a tool caller. Single-restaurant cart.
- Preview captures the cart plus profile and computed ETA. Placement checks expiration, ownership, version, full snapshot equality and current dietary/budget restrictions inside a single transaction. Confirmation is consumed atomically with creating order and items and deleting cart. Simultaneous replay cannot duplicate an order.
- Additional approval challenge exists for amount > ₹2,000. The database cannot independently prove that an external assistant heard the human say yes; the web agent requires separate explicit turns.
- Restaurant descriptions are deliberately omitted from catalogue responses. Allergen normalization covers actual dataset values and common aliases. Food allergy claims are limited to supplied dataset tags, not real-world cross-contact guarantees.
- Haversine distance at 20 km/h + maximum prep minutes provides simulated ETA. The status simulator is accelerated (30/60/120/180 sec) and catches up missed stages on tracking/cancel calls, serialized under an order row lock. Streamlit polls every five seconds. No separate scheduler or SSE tracking push.
- User profile is an explicit source of constraints; one-off chat requests apply additional filters. Conversation state is retained in the web session and lost on refresh/login reset. A profile update invalidates outstanding checkout. The signed-in order list supplies a recent ID. The planner reads it via track_order and checks get_menu before offering repeat dishes. No separate preference database is maintained. Group orders and weather suggestions are outside this build.
- LLM provider is optional, confined to typed read-only search hints. The model receives search text, never the bearer token or backend order authority. Voice sends audio only on request to the configured Groq service, then requires transcript review. Browser speech synthesis handles playback. For deterministic commands local rules manage multi-turn edits and clarification. Text streamed to the interface is generated from completed tool results; no model token streaming is claimed.
- A service role credential bypasses RLS; keep it private. Local demo auth is only for development. Real Supabase Auth/JWT, hosted SDK operations and deployment need live configuration and end-to-end verification by the owner.
