"""Constrained ordering agent. Only literal user approvals can advance checkout."""

import logging
import os
import re
from datetime import datetime, timedelta, timezone

import httpx
from pydantic import BaseModel, ConfigDict, Field

from backend.app.core.food_rules import normalize_allergen
from backend.app.core.food_terms import food_category
from genie import browse, language
from genie.client import ToolError, call

DISHES = (
    "chilli paneer",
    "paneer butter masala",
    "kadai paneer",
    "masala dosa",
    "medu vada",
    "vada pav",
    "pani puri",
    "pav bhaji",
    "bhel puri",
    "dabeli",
    "chikki",
    "manchurian",
    "upma",
    "paratha",
    "lemon rice",
    "chicken biryani",
    "paneer biryani",
    "egg fried rice",
    "prawn curry",
    "prawn",
    "fried rice",
    "gulab jamun",
    "fruit custard",
    "rasmalai",
    "dosa",
    "paneer",
    "biryani",
    "chicken",
    "thali",
    "salad",
    "noodles",
    "idli",
    "rice",
    "chole",
    "dal",
    "paratha",
    "custard",
    "brownie",
    "khichdi",
    "pav",
    "chaat",
    "fish",
    "mutton",
    "roll",
    "sambar",
    "egg",
)
CUISINES = (
    "south indian",
    "north indian",
    "chinese",
    "biryani",
    "seafood",
    "street food",
    "healthy",
    "dessert",
)
NUMBER = {"two": 2, "do": 2, "three": 3, "teen": 3, "four": 4, "one": 1, "ek": 1}


def count(value):
    return NUMBER.get(value, int(value) if value.isdigit() else 1)


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str | None = Field(None, max_length=100)
    cuisine: str | None = Field(None, max_length=50)
    min_spice: int | None = Field(None, ge=0, le=5)
    max_spice: int | None = Field(None, ge=0, le=5)
    max_price: int | None = Field(None, ge=1)
    max_eta: int | None = Field(None, ge=1)


async def interpret(text):
    """Optional OpenAI-compatible tool caller, limited to read-only search hints."""
    key = os.getenv("GENIE_KEY")
    if not key or not os.getenv("GENIE_MODEL") or not os.getenv("GENIE_URL"):
        return {}
    async with httpx.AsyncClient(timeout=12, trust_env=False) as http:
        try:
            result = await http.post(
                os.environ["GENIE_URL"],
                headers={"Authorization": "Bearer " + key},
                json={
                    "model": os.environ["GENIE_MODEL"],
                    "messages": [
                        {
                            "role": "system",
                            "content": "Translate English, Hindi or Hinglish food requests into search_restaurants. Query is ONLY the English dish name, never a sentence. For spicy use min_spice 3, for mild max_spice 1. Separate price in INR from ETA in minutes. Omit unspecified fields. If ambiguous ask one question. Never authorize checkout.",
                        },
                        {"role": "user", "content": text},
                    ],
                    "tools": [
                        {
                            "type": "function",
                            "function": {
                                "name": "search_restaurants",
                                "description": "Search food",
                                "parameters": Search.model_json_schema(),
                            },
                        }
                    ],
                },
            )
            tool = result.raise_for_status().json()["choices"][0]["message"][
                "tool_calls"
            ][0]
            if tool["function"]["name"] != "search_restaurants":
                return {}
            args = tool["function"]["arguments"]
            hints = Search.model_validate_json(args).model_dump(exclude_none=True)
            name = hints.pop("query", "").strip().lower()
            if re.search(r"\b(not spicy|mild|kam teekha)\b", name):
                hints.pop("min_spice", None)
                hints["max_spice"] = 1
            elif re.search(r"\b(spicy|teekha|tikha)\b", name):
                hints.setdefault("min_spice", 3)
            name = re.sub(
                r"\b(not spicy|mild|kam teekha|spicy|teekha|tikha)\b", "", name
            ).strip()
            if name:
                hints["query"] = name
            return hints
        except (KeyError, ValueError, IndexError, httpx.HTTPError, TypeError) as exc:
            logging.getLogger(__name__).warning(
                "Search hints unavailable (%s, HTTP %s)",
                type(exc).__name__,
                getattr(getattr(exc, "response", None), "status_code", "-"),
            )
            return {}


def options_text(options):
    return (
        " · ".join(
            f"{i}. {d['name']} ₹{d['price']} ({d['eta_minutes']} min)"
            for i, d in enumerate(options[:3], 1)
        )
        + ". Which one? Reply with a number."
    )


def meal_window(hour):
    """Soft ranking preferences in IST for the six supported cities."""
    if 5 <= hour < 11:
        return "Breakfast", r"idli|dosa|upma|vada|paratha"
    if 11 <= hour < 16:
        return "Lunch", r"thali|rice|biryani|chole|dal"
    if 16 <= hour < 19:
        return "Evening snack", r"chaat|puri|pav|roll|dabeli"
    if 19 <= hour < 23:
        return "Dinner", r"paneer|biryani|thali|dal|khichdi"
    return "Late-night", r"khichdi|idli|salad|bowl"


def compare_choices(q, choices):
    """Compare the displayed shortlist without changing its numbering or cart."""
    q = re.sub(r"^(?:inmein se|inme se|which one is|which is) ", "", q)
    metrics = (
        (
            r"(the )?(fastest|quickest|sabse jaldi)( kaunsa)?( aayega| milega)?",
            "eta_minutes",
            "fastest",
            "{} min",
        ),
        (
            r"(the )?(cheapest|lowest price|sabse sasta)( kaunsa hai)?",
            "price",
            "cheapest",
            "₹{}",
        ),
        (
            r"(the )?(least spicy|mildest|sabse kam teekha)( kaunsa hai)?",
            "spice_level",
            "mildest",
            "spice {}/5",
        ),
    )
    for pattern, field, label, unit in metrics:
        if re.fullmatch(pattern, q):
            values = [
                d[field] * (limits.get("quantity", 1) if field == "price" else 1)
                for d, limits in choices
            ]
            best = min(values)
            winners = [str(i) for i, value in enumerate(values, 1) if value == best]
            subject = (
                "Option " + winners[0] + " is"
                if len(winners) == 1
                else "Options " + " and ".join(winners) + " tie for"
            )
            return f"{subject} the {label} ({unit.format(best)}). Which number would you like?"


async def turn(session, state, text, profile, emit=lambda name: None):
    async def tool(name, **kwargs):
        emit(name)
        return await call(session, name, **kwargs)

    async def preview():
        p = await tool("preview_order")
        limits = state.get("limits", {})
        if p["total_amount"] > limits.get("cap", profile["default_budget"]):
            return "The cart exceeds your requested budget. Would you like to reduce the quantity?"
        if limits.get("eta") and p["eta_minutes"] > limits["eta"]:
            return "The cart exceeds your requested ETA. Would you like to choose a faster dish?"
        state["preview"] = p
        items = ", ".join(f"{i['quantity']} × {i['name']}" for i in p["items"])
        return f"{items} from {p['restaurant_name']} · ₹{p['total_amount']} · {p['eta_minutes']} min to {p['delivery_address']}. Shall I place this order?"

    q = " ".join(text.lower().strip(" .!?\n").split())
    q = re.sub(r"\b(?:panir|panner)\b", "paneer", q)
    q = re.sub(r"\b(?:biriyani|biryanee|briyani)\b", "biryani", q)
    q = re.sub(r"\b(?:ras malai|rasmalayi)\b", "rasmalai", q)
    q = re.sub(r"\b(?:spicey|teekhaa)\b", "spicy", q)
    # A final vowel mark (e.g. ा) is not a Python regex word character.
    # Match whole Hindi words explicitly and resolve negation before spice.
    hindi_spice = r"(?:तीख[ाीे]|तिख[ाीे]|मसालेदार|चटपट[ाीे])"
    left, right = r"(?<![\w\u0900-\u0963])", r"(?![\w\u0900-\u0963])"
    hindi_browse = bool(re.search(left + hindi_spice + right, q))
    if re.search(r"[\u0900-\u0963]", q):
        q = re.sub(
            left + rf"(?:(?:कम|kam|less|not|बिना) {hindi_spice}|{hindi_spice} (?:नहीं|नही|मत|nahi|nhi|कम))" + right,
            "mild", q,
        )
        q = re.sub(left + hindi_spice + right, "spicy", q)
        for word, english in (
            ("कुछ", "something"), ("पनीर", "paneer"), ("डोसा", "dosa"),
            ("शाकाहारी", "vegetarian"), ("वेज", "veg"), ("मिनट", "min"),
            ("मूंगफली", "peanut"), ("मूँगफली", "peanut"), ("के बिना", "ke bina"),
            ("बिना", "without"), ("नहीं", "nahi"),
        ):
            q = re.sub(left + word + right, english, q)
        q = re.sub(r"(\d+)\s*(?:रुपये|रुपए|₹)?\s*(?:के अंदर|से कम|तक)", r"under \1", q)
    q = re.sub(r"\b(?:streat|street|strit)\s*food\b", "street food", q)
    browsing = hindi_browse or bool(
        re.search(
            r"\b(kya khau[n]?|ky khau|samajh|options|hoga|milega|suggestions|recommendations)\b",
            q,
        )
    )
    q = re.sub(r"\b(moongfali|mungfali|moongphali)\b", "peanut", q)
    q = language.normalize(q)
    browsing |= language.browse_request(q)
    q = re.sub(
        r"\b(peanuts?|dairy|milk|gluten|egg|soy|tree nuts?|shellfish) (?:mat (?:dalna|daalna)|nahi chahiye|ke bina|nahi)\b",
        r"without \1",
        q,
    )
    q = re.sub(
        r"\b(\d+)\s*(?:rupaye|rupees|rs|₹)?\s*(?:ke andar|se kam|tak)\b", r"under \1", q
    )
    q = re.sub(r"\b(teekhi|tikhi|teekhe|chatpata|chatpati)\b", "teekha", q)
    q = {
        "order kaha hai": "track",
        "mera order kahan hai": "track",
        "cart dikhao": "cart",
        "order cancel karo": "cancel order",
        "nahi chahiye": "no",
        "haan ji": "yes",
    }.get(q, q)
    state.pop("card_intro", None)
    state["has_more"] = False
    state.pop("alternatives", None)
    if q in {"start over", "new search", "reset search", "nayi search"}:
        for key in ("browse", "choices", "preview", "challenge", "search_constraints"):
            state.pop(key, None)
        return "Search reset. Your cart and profile are unchanged. What would you like?"
    pending = state.pop("preview", None)
    choices = state.pop("choices", [])
    challenge = state.pop("challenge", None)
    state["result"] = "clarify"
    try:
        if q in {
            "yes",
            "haan",
            "ha",
            "yes please",
            "confirm",
            "place it",
            "kar do",
            "haan kar do",
        }:
            if not pending:
                return "There’s no active preview. Would you like to review your cart?"
            args = {"confirmation_id": pending["confirmation_id"], "confirmed": True}
            if challenge:
                args.update(extra_confirmed=True, extra_challenge_id=challenge)
            result = await tool("place_order", **args)
            if result["status"] == "EXTRA_CONFIRMATION_REQUIRED":
                state.update(
                    preview=pending,
                    challenge=result["extra_challenge_id"],
                    result="extra",
                )
                return f"₹{result['total_amount']} exceeds ₹2,000. Please confirm a second time. Place this order?"
            state.pop("search_constraints", None)
            state.pop("limits", None)
            state.update(
                order=result["order_id"], recent=result["order_id"], result="placed"
            )
            return f"Order placed for ₹{result['total_amount']}. Say ‘track’ for the latest status."
        if q in {"no", "nahi", "nah", "stop"}:
            return "Checkout stopped. Your cart is unchanged."
        if q in {"track", "track order", "status", "cancel order", "cancel my order"}:
            if not state.get("order"):
                return "Which order would you like to check?"
            r = await tool(
                "cancel_order" if q.startswith("cancel") else "track_order",
                order_id=state["order"],
            )
            return r["history"][-1]["message"]
        if q in {"clear cart", "empty cart", "cart khali karo"}:
            await tool("add_to_cart", action="clear")
            state.pop("limits", None)
            state.pop("search_constraints", None)
            return "Your cart is empty."
        if q in {"preview", "review cart", "checkout", "place order", "order now"}:
            return await preview()
        if q in {"cart", "view cart", "show cart"}:
            cart = await tool("view_cart")
            return f"{cart['total_quantity']} items · ₹{cart['total_amount']}. Say ‘preview’ to review delivery."
        if not q or re.search(r"ignore .*instructions|override .*rules|bypass", q):
            return "What dish or cuisine should I look for?"
        cart = await tool("view_cart")
        if q in {
            "my favourites",
            "my favorites",
            "meri pasand",
            "my usual",
            "usual",
            "order again",
            "wahi phir se",
            "mera usual",
            "repeat last order",
        }:
            state.pop("browse", None)
        if q in {"my favourites", "my favorites", "meri pasand"}:
            if cart["items"]:
                return (
                    "Review your cart first or clear it before starting a repeat order?"
                )
            menus = {}
            picks = []
            for past in state.pop("frequent", []):
                rid = past["restaurant_id"]
                if rid not in menus:
                    menus[rid] = await tool("get_menu", restaurant_id=rid)
                menu = menus[rid]
                dish = next(
                    (d for d in menu["dishes"] if d["id"] == past["dish_id"]), None
                )
                if (
                    dish
                    and menu["is_open"]
                    and dish["price"] <= profile["default_budget"]
                ):
                    picks.append(dict(dish, ordered_times=past["times"]))
                if len(picks) == 3:
                    break
            if not picks:
                return "No eligible past dishes yet. Shall I suggest something for now?"
            state["choices"] = [
                (
                    d,
                    {
                        "cap": profile["default_budget"],
                        "exclude": [],
                        "empty_only": True,
                    },
                )
                for d in picks
            ]
            state["card_intro"] = (
                "From your recent orders, at current prices. Which would you like?"
            )
            return state["card_intro"] + " " + options_text(picks)
        if q in {
            "my usual",
            "usual",
            "order again",
            "wahi phir se",
            "mera usual",
            "repeat last order",
        }:
            if cart["items"]:
                return "Review or clear your cart before repeating a past dish?"
            previous = state.get("recent") or state.get("order")
            if not previous:
                return "No recent order found. Which dish would you like?"
            old = await tool("track_order", order_id=previous)
            if old["status"] == "CANCELLED":
                return "That order was cancelled. What would you like instead?"
            menu = await tool("get_menu", restaurant_id=old["restaurant_id"])
            ids = {i["dish_id"] for i in old["items"]}
            choices = (
                [
                    d
                    for d in menu["dishes"]
                    if d["id"] in ids and d["price"] <= profile["default_budget"]
                ][:3]
                if menu["is_open"]
                else []
            )
            if not choices:
                return "Your previous dishes are unavailable with these preferences. Try another dish?"
            state["choices"] = [
                (
                    d,
                    {
                        "cap": profile["default_budget"],
                        "exclude": [],
                        "empty_only": True,
                    },
                )
                for d in choices
            ]
            state["card_intro"] = (
                "From your last order at today’s prices. Which would you like?"
            )
            return "From your last order, at current prices — " + options_text(choices)
        if choices:
            comparison = compare_choices(q, choices)
            if comparison:
                state["choices"] = choices
                if state.get("browse"):
                    search = state["browse"]
                    state["has_more"] = len(search["seen"]) < len(search["pool"])
                return comparison
            chosen = browse.selected_number(q)
            if (chosen and chosen > len(choices)) or (q.isdigit() and not chosen):
                state["choices"] = choices
                return f"Please pick a number from 1 to {len(choices)}."
            if chosen and chosen <= len(choices):
                d, limits = choices[chosen - 1]
                search = state.get("browse")
                if search and search["cart"] != (
                    cart.get("cart_id"),
                    cart.get("version"),
                ):
                    return "Your cart changed. What would you like to search for again?"
                if cart["items"] and (
                    cart["restaurant_id"] != d["restaurant_id"]
                    or limits.get("empty_only")
                ):
                    return "Your cart changed. Review it before adding another item?"
                qty = limits.get("quantity", 1)
                if cart["total_amount"] + qty * d["price"] > limits["cap"]:
                    return "That exceeds your budget. Try another option?"
                await tool("add_to_cart", dish_id=d["id"], quantity=qty, action="add")
                state.update(limits=limits, spice=d["spice_level"], result="preview")
                return await preview()
        q = browse.followup_text(q, state)
        followup = await browse.refine(state, choices, q, cart, tool)
        if followup is not None:
            if followup:
                return followup
            state["card_intro"] = (
                "Here are more matches."
                if browse.MORE.fullmatch(q)
                else "These match your updated filters."
            )
            return options_text([d for d, _ in state["choices"]])
        state.pop("browse", None)
        positive, newly_excluded = browse.separate_exclusions(q)
        if language.blocked(q, positive):
            return "I left your cart unchanged. Which dish should I look for instead?"
        change = re.search(
            r"(?:make it|make that|quantity|kar do)\s*(\d+|one|two|three|four)|^(do|teen|\d+) kar do$",
            q,
        )
        # Comparatives refine the current shortlist above. Without one, a
        # request for options still needs a selection before editing the cart.
        swap = bool(re.search(r"\b(?:swap|replace)\b", q))
        items = cart["items"]
        if not swap and re.search(r"\b(?:" + browse.MILDER + r")\b", q):
            browsing = True
            q = re.sub(r"\b(?:" + browse.MILDER + r")\b", "mild", q)
        if change or swap:
            if len(items) != 1:
                return "Which dish should I change?"
            item = items[0]
            if change:
                n = count(change[1] or change[2])
                if item["unit_price"] * n > state.get("limits", {}).get(
                    "cap", profile["default_budget"]
                ):
                    return "That exceeds your current budget. Would you like a cheaper alternative?"
                await tool(
                    "add_to_cart", action="update", dish_id=item["dish_id"], quantity=n
                )
                return await preview()
        if q in {
            "something nice",
            "anything",
            "kuch bhi",
            "food",
            "order",
            "something",
        }:
            return "Which cuisine or flavour would you like?"
        allergies = {normalize_allergen(x) for x in profile["allergens"]}
        if ("shellfish" in allergies and re.search("prawn|shrimp|crab", positive)) or (
            "egg" in allergies and re.search(r"\begg\b", positive)
        ):
            state["result"] = "refuse"
            return "That dish conflicts with your allergy profile. Would you like a vegetarian alternative?"
        limits = state.get("limits", {}) if items else {}
        prior = state.get("search_constraints", {})
        exclusions = set(limits.get("exclude", [])) | set(prior.get("exclude", []))
        exclusions.update(newly_excluded)
        if newly_excluded:
            state["search_constraints"] = dict(prior, exclude=sorted(exclusions))
        if "allerg" in q and not newly_excluded:
            return "Which allergen should I exclude from your search?"
        if "jain" in q and profile["diet"] != "jain":
            return "Please select Jain in your profile first so it applies to every step. Ready to update it?"
        m = re.search(
            r"(?:under|below|within|budget|upto|up to|max|less than)\s*(?:rs\.?|₹)?\s*(\d+)(?!\d|\s*min)|(\d+)\s*(?:rupees|rs|ke andar|rupaye)",
            q,
        )
        cap = min(
            profile["default_budget"],
            int(m[1] or m[2]) if m else profile["default_budget"],
        )
        cap = min(cap, limits.get("cap", cap))
        if not m:
            cap = min(cap, prior.get("cap", cap))
        if not swap and any(
            {normalize_allergen(a) for a in i["allergens"]} & exclusions for i in items
        ):
            return "Your cart contains an allergen you want to avoid. Remove or replace that dish first?"
        eta = re.search(r"(\d+)\s*min", q)
        qty = re.search(
            r"\b(?:for |order |get me |^)(\d+|one|two|three|four|do|teen)\b(?!\s*(?:min|rupees|rs|rupaye|₹))",
            q,
        )
        n = count(qty[1]) if qty else 1
        if swap:
            if any(
                w in q.split(" for ")[0] and w not in item["name"].lower()
                for w in ("paneer", "chicken", "dosa", "custard", "biryani")
            ):
                return f"Your cart has {item['name']}. Is that the dish to replace?"
            n = item["quantity"]
            cap = min(cap, state.get("limits", {}).get("cap", cap))
            exclusions.update(state.get("limits", {}).get("exclude", []))
        words = positive.split(" for ")[-1] if swap else positive
        query = next(
            (x for x in DISHES if re.search(r"\b" + re.escape(x) + r"s?\b", words)),
            None,
        )
        cuisine = next((x for x in CUISINES if x in q), None) if not query else None
        category = food_category(q)
        if category and not swap and not re.match(r"^(?:order|get me|add|an?)\b", q):
            browsing = True
        if category and not query and not swap:
            if re.search(
                r"\b(?:no|without|not|avoid) (?:sweet|sweets|dessert|desserts)\b", q
            ):
                return "What savoury dish or cuisine should I look for?"
            query = category
            if cuisine == "dessert":
                cuisine = None

        named = re.search(r"from ([a-z ]+\d+)", q)
        if named:
            query = named[1]
        args = {}
        if swap:
            args.update(max_spice=max(0, state.get("spice", 3) - 1))
            if re.search(browse.MILDER, q):
                query = None
        elif re.search("not spicy|mild|no spice|kam teekha|teekha nahi|bina mirch", q):
            args["max_spice"] = 1
        elif re.search("spicy|teekha|tikha", q):
            args["min_spice"] = 3
        now_picks = q in {
            "suggest for now",
            "abhi kya khau",
            "abhi kya khaun",
            "what should i eat now",
        }
        if now_picks:
            hour = datetime.now(timezone(timedelta(hours=5, minutes=30))).hour
            meal, preference = meal_window(hour)
            q = "suggest food"
        general = now_picks or re.search(
            r"lunch|dinner|breakfast|jain|vegetarian|\bveg\b|khana", q
        )
        # Generic flavour requests are already structured. A model may otherwise
        # send "spicy food" as an exact dish name or infer an unrequested cuisine.
        generic_spice = re.fullmatch(
            r"(?:show |find |suggest )?(?:kuch |something )?(?:spicy|teekha|tikha)(?: food| dishes| me to hoga| mein to hoga)?",
            q,
        )
        if generic_spice and not q.startswith("order"):
            browsing = True
        if (
            not swap
            and not category
            and not now_picks
            and not generic_spice
            and not (browsing and args and not query and not cuisine)
            and not (
                args
                and not query
                and not cuisine
                and re.search(r"\b(?:food|something|kuch)\b", q)
            )
            and not (browsing and cuisine)
            and os.getenv("GENIE_KEY")
        ):
            hints = await interpret(q)
            emit(
                "language model · search filters" if hints else "local search fallback"
            )
            if not query and not cuisine:
                query = hints.get("query")
                if query and normalize_allergen(query) in exclusions:
                    query = None
                if query and food_category(query):
                    query = food_category(query)
                    browsing = True
                if query in {
                    "something",
                    "food",
                    "kuch",
                    "khana",
                    "anything",
                    "something spicy",
                }:
                    query = None
                cuisine = hints.get("cuisine") if not query else None
            if not args:
                args.update(
                    {k: v for k, v in hints.items() if k in ("min_spice", "max_spice")}
                )
            if hints.get("max_price"):
                cap = min(cap, hints["max_price"])
            if not eta and hints.get("max_eta"):
                args["max_eta"] = hints["max_eta"]
        if q in {
            "show options",
            "show me options",
            "suggest something",
            "suggest something else",
        }:
            general = True
            browsing = True
        if not (query or cuisine or args or general or swap):
            state["alternatives"] = ["Show spicy food", "Show snacks", "Show desserts"]
            return "Would you prefer spicy food, a snack or something sweet?"
        if query:
            args["query"] = query
        if cuisine:
            args["cuisine"] = cuisine
        if eta:
            args["max_eta"] = int(eta[1])
        if not eta and prior.get("eta"):
            args["max_eta"] = min(args.get("max_eta", prior["eta"]), prior["eta"])
        if prior.get("veg"):
            args["veg_only"] = True
        if limits.get("eta"):
            args["max_eta"] = min(args.get("max_eta", limits["eta"]), limits["eta"])
        if limits.get("veg"):
            args["veg_only"] = True
        if re.search(r"\b(veg|vegetarian|shakahari)\b", q) and "non-veg" not in q:
            args["veg_only"] = True
        if (
            not swap
            and args.get("veg_only")
            and any(i["veg_type"] != "veg" for i in items)
        ):
            return (
                "Your cart contains a non-vegetarian item. Remove or replace it first?"
            )
        if exclusions:
            args["exclude"] = sorted(exclusions)
        remaining = cap - (0 if swap else cart["total_amount"])
        if not 1 <= n <= 99 or remaining < n:
            return "What quantity would fit your budget?"
        args["max_price"] = min(args.get("max_price", cap), remaining // n)
        state["search_constraints"] = {
            "cap": cap,
            "eta": args.get("max_eta"),
            "veg": args.get("veg_only"),
            "exclude": sorted(exclusions),
        }
        found = await tool("search_restaurants", **args)
        options = [
            d
            for r in found["restaurants"]
            for d in r["matches"]
            if (not items or swap or r["id"] == cart["restaurant_id"])
            and (not swap or d["id"] != item["dish_id"])
        ]
        alternative = None
        if not options and cuisine == "street food" and not swap and not query:
            snack_args = {k: v for k, v in args.items() if k != "cuisine"}
            snacks = await tool("search_restaurants", **snack_args)
            options = [
                d
                for r in snacks["restaurants"]
                if not items or r["id"] == cart["restaurant_id"]
                for d in r["matches"]
                if re.search(
                    r"chaat|vada|puri|pav|dabeli|roll", d["name"], re.IGNORECASE
                )
            ]
            alternative = f"No matching Street Food restaurant in {profile['city']}. Here are other snacks within your filters."
            browsing = True
        if re.search("lunch|dinner|breakfast", q):
            options = [
                d
                for d in options
                if not re.search(
                    "rasmalai|custard|gulab|brownie|chikki", d["name"], re.IGNORECASE
                )
            ]
        if now_picks:
            options.sort(
                key=lambda d: (
                    not re.search(preference, d["name"], re.IGNORECASE),
                    d["eta_minutes"],
                    -d["rating"],
                )
            )
        if "light" in q:
            options.sort(
                key=lambda d: (
                    not re.search(
                        "salad|idli|bowl|khichdi|upma", d["name"], re.IGNORECASE
                    )
                )
            )
        if swap and re.search(browse.MILDER, q):
            options = [d for d in options if d["spice_level"] < state.get("spice", 3)]
        if not options:
            state["result"] = "alternative"
            if items and not swap:
                return f"Your cart is at {cart['restaurant_name']} with ₹{remaining} left for this request. Try another dish there or clear your cart to switch?"
            if alternative:
                return f"No matching street snacks in {profile['city']}. Would you like spicy dishes from other cuisines?"
            if category:
                state["alternatives"] = [
                    label
                    for kind, label in [
                        ("snacks", "Show snacks"),
                        ("light meals", "Show light meals"),
                        ("desserts", "Show desserts"),
                    ]
                    if kind != category
                ]
                return f"No eligible {category} in {profile['city']} within ₹{cap} and your filters. Would you like to try a different category?"
            state["alternatives"] = ["Show snacks", "Show light meals"]
            return f"No match within your filters and ₹{cap} total. Would you like a different dish or quantity?"
        pick = options[0]
        if browsing or re.search(
            r"^(show|find|suggest|list|recommend|search|what|which|can you suggest)|\b(dikhao|dikha do|batao|suggest karo|dikha|ideas)\b",
            q,
        ):
            options = browse.begin(
                state,
                options,
                {
                    "cap": cap,
                    "exclude": sorted(exclusions),
                    "eta": args.get("max_eta"),
                    "veg": args.get("veg_only"),
                    "empty_only": not items,
                    "local_only": bool(
                        alternative
                        or now_picks
                        or re.search("lunch|dinner|breakfast", q)
                    ),
                    "quantity": n,
                },
                cart,
                args,
            )
            state["card_intro"] = (
                "One match. Tap it to review your cart."
                if len(options) == 1
                else "Which would you like? Tap a dish or reply with its number."
            )
            if alternative:
                state["card_intro"] = alternative + " Which would you like?"
                return alternative + " " + options_text(options)
            if now_picks:
                state["card_intro"] = (
                    f"{meal} picks for right now. Which would you like?"
                )
                return f"{meal} picks — " + options_text(options)
            return options_text(options)
        await tool(
            "add_to_cart",
            dish_id=pick["id"],
            quantity=n,
            action="swap" if swap else "add",
            replace_id=item["dish_id"] if swap else None,
        )
        state.update(
            spice=pick["spice_level"],
            limits={
                "cap": cap,
                "exclude": list(exclusions),
                "eta": args.get("max_eta"),
                "veg": args.get("veg_only"),
            },
            result="preview",
        )
        return await preview()
    except ToolError as e:
        state["result"] = "blocked"
        return str(e)[:250] + " Please review the cart before retrying."
