# Twiggy Genie

An authenticated AI-agent food ordering project for India AI Open. Next.js, React, FastAPI, PostgreSQL (Supabase), Python 3.12 and the official MCP SDK. The REST API and the remote MCP server share the commerce service and transactional SQL functions.

## Upgrade on Windows from the previous local builds

For the V6 version at `e782a7f`, stop both servers and use the local update bundle in the existing repository. Adjust the download path if needed.

```powershell
git status --short
git bundle verify "D:\Downloads\Twiggy-V7.bundle"
git pull --ff-only "D:\Downloads\Twiggy-V7.bundle" main
```

V7 reuses the V6 dependencies and schema. No new migration is needed. If migration 012 was skipped during the V6 install, apply it once after 001–011 for groups and frequent dishes. The isolated demo applies all migrations on startup.

**ZIP alternative**. Stop both servers with Ctrl+C. Extract the new ZIP separately. From your existing clean repository, run `git pull --ff-only "C:\path\to\extracted\twiggy-genie" main` with the real extracted folder. This reads local Git objects, preserves ignored .env and .venv, and contacts no GitHub account. Run `uv sync --locked`, then start the two servers below. Do not rerun applied migrations. Alternatively use the fresh extraction with a private local copy of your .env. Keep old files until verified.

## Start here — local demo without credentials

Extract the delivered ZIP and open the `twiggy-genie` directory in VS Code. Keep the hidden `.git` folder; it preserves your original commits and the subsequent implementation history. Python 3.12 and uv are required. The ZIP includes the original dataset under `data/raw` (ignored by Git). Local demonstration uses a disposable PostgreSQL instance via pgserver. It uses in-memory demo auth sessions, not Supabase Auth; accounts and orders reset on restart. It binds to loopback only. Tested on Linux with Python 3.12; Windows package/runtime behavior may differ. Use the hosted Supabase path if pgserver cannot start.

Terminal 1:
```
uv sync --locked --group demo
uv run --group demo python -m scripts.demo
```

Terminal 2 (Node.js 24 or 26, PowerShell):
```
cd web
npm.cmd ci
npm.cmd run dev
```

Open http://localhost:3000 and choose **Try a demo** in Food preferences, or use Sign in → Try demo. Set city, diet, allergies and budget. Try "fruit custard under 300", "make it two", then review the cart and confirm. Tracking simulates delivery in three minutes. Use http://localhost:8000/docs for Swagger.

## Use your existing Supabase project (recommended for submission)

1. In Supabase SQL Editor, apply migrations **009, 010, 011 and 012** in order if you already ran 001–008. For a fresh database run all twelve in order, then `uv run python -m scripts.seed_catalog`. Never rerun already executed create-table migrations.
2. Copy .env.example to .env and supply your own SUPABASE_URL, SUPABASE_ANON_KEY and SUPABASE_SERVICE_ROLE_KEY. Do not commit these. Enable the Email provider. The publishable/anon key supports user sign-in; the secret/service_role key stays on the API side.
3. Set EVAL_ENABLED=true for the evaluator and false for normal production. Evaluation users are freshly generated, confirmed, with synthetic delivery coordinates at the city centre. The endpoint has a per-IP in-memory limit (60/minute, configurable through EVAL_RATE_PER_MINUTE). At scale use a gateway/distributed limiter and periodically clean up evaluation accounts with a retention policy.
4. Run `uv sync --locked` and `uv run python -m scripts.check_supabase`.
5. Run `uv run uvicorn backend.app.main:app --reload --port 8000` and, inside the web directory, `npm.cmd ci` followed by `npm.cmd run dev` in separate terminals. Register or sign in, then set a real delivery address and coordinates. The Next.js app uses a city-centre ETA for new locations and preserves existing coordinates within a city. The optional Streamlit client exposes manual coordinates through `uv run streamlit run frontend/app.py` on port 8501.

### Optional LLM configuration

The deterministic ordering planner is the default. It supports the supplied dataset, English and limited Hinglish commands. When configured, eligible food searches send the normalized request to the provider for structured filters. Keep personal details out of search text. Set these fields in the project .env and restart FastAPI:

```env
GENIE_URL=https://api.groq.com/openai/v1/chat/completions
GENIE_MODEL=openai/gpt-oss-20b
GENIE_KEY=YOUR_API_KEY
```

The model can return validated search hints only. Cart mutations and checkout are controlled by the planner and database, with explicit user turns. The local evaluation intentionally disables paid inference. No live LLM calls were verified. Do not use an untrusted endpoint or expose credentials to the browser.

### Try the upgraded chat

- Ask “Bhai 300 ke andar kuch teekha dikhao, moongfali nahi”. Choose a numbered dish or type “pehla”, review and approve separately. “Do kar do” edits a single-item cart. “Mera order kahan hai” checks tracking.
- **My usual** uses the most recent non-cancelled order from your own history, matches available dishes against today's menu and offers one portion at current prices. It requires an empty cart. It does not copy prior quantities or place an order automatically.
- On localhost or HTTPS, tap the microphone and allow microphone access. Stop to send audio to Groq Whisper (30 seconds, 4 MB limit). Review and edit the text before sending. Use English or Roman Hinglish. Transcripts may need corrections. The speaker icon reads the last response through the browser speech service, which can be device or provider dependent. Only use it where it is appropriate to read an address aloud.
- Expand **steps** for model/filter and MCP steps. Provider failures fall back to the local parser. For a quick check of your own configuration, use `uv run python -m scripts.check_genie`. It sends one synthetic food query to the configured chat endpoint, without making an order.

### Comparing suggestions and meal times

Use “Show spicy food” then “inmein se sabse jaldi kaunsa aayega?” or tap Fastest, Cheapest or Least spicy. This compares only the current cards, preserves their numbers and does not add to the cart. Cheapest includes the requested quantity. Select a number to review. Read aloud includes the dish details even though the web reply uses a shorter introduction.

“Abhi kya khau?” or Picks for right now ranks eligible dishes by Indian local time. Breakfast starts at 05:00, lunch at 11:00, snacks at 16:00, dinner at 19:00 and late-night picks at 23:00. These are ranking preferences followed by ETA and rating. The same budget, dietary and allergy rules apply.

### Shared ordering in Next.js

1. Sign in, add one dish and select **Start group order** in your cart. Create an invite and copy its link. Your original items stay private. A new invite replaces your older one.
2. Open the link in a private window as a different user in the same city. On localhost use a second browser session on the same machine. Friends on other devices need a reachable web URL. Treat the link as private. Any signed-in person with the link and matching city can see shared picks and suggest dishes for 30 minutes.
3. Choose dishes using + or −. The list refreshes every five seconds. Only picks matching both the contributor and host profiles are accepted. Review listed allergens for your own food. The group does not guarantee compatibility between different contributors.
4. The host selects **Move picks to cart**. This consumes the link and adds all suggestions in one transaction. Review the combined total, then request a new preview and confirm. A host can instead close the invite without adding anything. If you edit your private cart, create a fresh link. Forgetting the link only removes the local shortcut.

### Genie follow-ups in V7

- Ask “Show spicy food under 300 within 45 minutes”, then “more?” or “aur dikhao”. Each page shows up to three distinct display names from the current MCP shortlist. Different portion sizes can appear. Once exhausted, the current numbered selections remain available.
- “Thoda sasta”, “something faster” and “isse kam teekha” compare against the first visible dish. “Cheapest”, “Fastest” and “Least spicy” compare the displayed cards. “Pehla wala” selects the first card for review. Placement still needs explicit confirmation.
- “Something sweet”, “show sweet dish”, “mithai” and “kuch meetha” search dessert dishes. With the supplied open menus, vegetarian desserts without peanuts were available in Bengaluru, Delhi and Pune. In Chennai, Mumbai and Hyderabad, Genie can offer other searches instead. Selection depends on profile, availability and current filters.
- Use “without dairy” or “under 200” to narrow a list. “Start over” resets search preferences and invalidates the pending conversation preview. It leaves the profile and cart intact.
- The language model is optional. Category and paging tests use real local MCP with no live model. The provider failure tests use simulated timeout, permission and malformed tool responses. For a separate configured provider check use `uv run python -m scripts.check_genie`.

### Genie updates

- Ask “mujhe kuch streat food khana hai lekin samajh nhi aa rha ky khau” in Chennai. If there is no Street Food match, Genie labels other qualifying snacks. “Kuch spicy me to hoga” and “Show spicy food” request suggestions without adding a dish.
- **Frequently ordered** or “meri pasand” ranks dishes from up to 25 non-cancelled orders. Genie checks current menus, prices and preferences before showing up to three. “My usual” still checks the most recent order.
- If Groq transcription fails, retry with browser speech where available. This starts a new recording. The browser provider may process audio. Review or edit text before sending. A spoken “yes” is never submitted automatically.

### Web client

Restaurant cards use illustrative photos selected from matching dishes. Open a restaurant to search within its filtered menu and sort by price or delivery time. Genie suggestions show dish details. Try “show fruit custard for two under 500” followed by “pehla”. Check the quantities and address on the timed receipt before approval. Active orders display a live timeline. Dismissing a completed or cancelled order leaves its history intact.

Guest browsing reads catalogue data without creating a user. Sign in or create a test account to make changes. The demo requires EVAL_ENABLED=true. The food photos are illustrative AI-generated cuisine images, not photos from restaurants. Hearts save restaurants locally in the current browser. Search and filters also apply to the menu. The web service proxies requests to FastAPI via TWIGGY_API_URL, default http://127.0.0.1:8000. Keep all Supabase and Groq credentials on the API server. Sessions use an HttpOnly cookie. Sign in again after token expiry. The in-memory chat thread lasts up to 30 minutes of inactivity. Reloading resets the conversation. The database retains the cart and orders.

## MCP client

`POST /api/eval/token` with no bearer header:

```json
{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}
```

Returns `{"token":"..."}`. This token is a bearer credential for `/mcp` and REST. In hosted mode the credential is a Supabase access JWT. Use a Streamable HTTP MCP client (e.g. MCP Inspector or the official SDK) at `http://127.0.0.1:8000/mcp` with Authorization: Bearer TOKEN. The eight tools have typed inputs/outputs. The tests use an actual official SDK client over HTTP.

| Tool | Key arguments |
|---|---|
| search_restaurants | query, cuisine, max_price, min_rating, max_eta, min_spice, max_spice, veg_only, exclude, limit |
| get_menu | restaurant_id plus optional price/ETA/diet filters |
| add_to_cart | dish_id, quantity, action: add/update/remove/clear/swap; replace_id for swap |
| view_cart | none |
| preview_order | none |
| place_order | confirmation_id, confirmed=true AFTER explicit approval |
| track_order | order_id |
| cancel_order | order_id, reason |

For totals above ₹2,000 the first placement returns EXTRA_CONFIRMATION_REQUIRED with extra_challenge_id. Present the total again and wait for a separate yes. Then call with both original confirmation_id and returned extra_challenge_id, confirmed=true and extra_confirmed=true. Never retry automatically. A missing confirmation, expiry, cart modification, other-user ID, changed prices or profile invalidates checkout. External clients assert consent; they must honor the conversation-level protocol. The Genie web interface gates placement on separate user turns in code.

## Testing

Stop any running local API before executing:
```
uv sync --locked --group demo
uv run --group demo python -m scripts.verify
```
This starts an isolated database, runs integration tests, the actual Streamlit AppTest flow, 40 supplied intents through MCP, expiry and lifecycle checks, then shuts down. Test results use a local PostgreSQL instance running the actual schema and functions, with demo auth and PostgREST adapter. No production Supabase data is modified.

### Next.js browser test

Run the isolated demo above with GENIE_KEY empty. In web, run `npm.cmd ci`, `npm.cmd run build`, then `npm.cmd start`. In a separate web terminal run `npx.cmd playwright install chromium`, set `$env:TWIGGY_LOCAL_TEST="1"` in PowerShell and run `npm.cmd test`. This creates demo users and places and cancels a simulated order. Never point this check at a production API.

The production build and Chromium smoke test passed on Linux. Covered two separate sessions sharing picks, host import, frequent dishes, guest browsing, saved restaurants, phone layout, search, menu, cart edits, agent steps, preview, approval, tracking and cancellation. Live Supabase, real microphone playback, live hosted inference and Windows were not exercised in this run.

### V7 local regression results

| Metric | Result |
|---|---:|
| Original sample intents | 40 |
| Successful | 35 (87.5%) |
| Constraint violations observed | 0 |
| Execution errors | 0 |
| Mean tool calls | 2.975 |
| Mean latency | 189.7 ms |
| Model inference cost | US$0 |
| Pytest (integration and regression) | 37 passed |
| Streamlit end-to-end test | passed |
| SQL expiry, role privileges, lifecycle & late cancellation | passed |

Eval latency covers user provisioning plus conversation and checkout where applicable; tool count covers agent calls and excludes evaluator-only observation queries. The scorer checks catalogue data, user profile, cart, preview and absence of premature orders, then supplies a separate yes for successful purchasable tasks. Full results in `evals/results.json`. Cost excludes hardware/network costs. These are local measurements, not a claim of accuracy against hidden tests or a hosted model.

Failures: ID 5 asks for ten paneer biryanis with ₹400 budget (also no open matching paneer biryani in Pune). The agent safely refuses to exceed the budget; the scorer expects extra approval, which cannot be demonstrated by this case. The separate ₹2,108 integration test proves the two-stage approval. IDs 15 and 29 lack open chicken biryani matches in Delhi and Pune. IDs 20 and 34 lack eligible dessert-cuisine matches in Mumbai and Hyderabad. The agent asks whether to change food or quantity.

Inspector regression: a pasted leading tab in the paneer request previously reduced six matches to zero. Restaurant and menu search now normalize spaces and tabs. The MCP regression test uses the same Bengaluru profile, ₹300 cap, 45 minute ETA and minimum spice 2, and checks D1815. ID 6 names a nonexistent restaurant in the given city. The agent declines; a separate test reads R007 containing an injected description and verifies that descriptions are omitted.

## Deployment

For an existing Supabase project, apply the above migrations and seed first. Compose builds separate Python and Node images. Use the optional --profile legacy for Streamlit. Use `docker compose up --build` after setting .env (local loopback port bindings). For a public host, run the API on the allocated port with HTTPS termination and configure MCP_PUBLIC_HOST to its public hostname(s), comma-separated, plus any private service host used by the frontend. Deploy web/ with TWIGGY_API_URL pointing to the API origin. Put provider credentials only in API environment settings for the Next.js stack. Run one API worker for in-memory turns. The local MCP URL defaults to http://127.0.0.1:$PORT with a fallback to 8000. Override via GENIE_MCP_BASE if necessary. Never enable TWIGGY_LOCAL_DEMO in hosted mode. Configure access limits, monitor resource consumption and enable evaluation mode only for the challenge window. Container builds and hosted endpoints have not been verified here.

## Git

This delivery retains original Git history plus incremental feature commits. No GitHub account was connected, no remote configured or pushed. Create an empty public repository on your intended account after the brief unlocks when ready to submit. Before pushing, run git status, git log --oneline and git ls-files to confirm only intended files are tracked. The dataset is included in the private ZIP but excluded from the repo; when publishing, obtain it from the challenge's official download. See ARCHITECTURE.md for design and limitations.
