"""Finite, thread-local result pages. No checkout or mutation authority."""

import re

from backend.app.core.food_rules import normalize_allergen

MORE = re.compile(
    r"(?:(?:show|give|suggest)(?: me)? )?(?:more|next|another|something else|what else|anything else|any more|other|different|aur|or|kuch aur|kuch or|aur kuch|और)(?: (?:options?|dishes|results|choices|suggestions|please|dikhao|batao|hai|bhi|दिखाओ))*"
)
CHEAPER = r"cheaper|less expensive|sast(?:a|i|e|ey)|kam price|budget friendly"
FASTER = r"faster|sooner|jaldi|quick delivery"
MILDER = r"less spicy|milder|kam teekha|kam tikha|less hot|less spice"
COST = r"(?:under|below|up to|max|budget|within)\s*₹?\s*(\d+)(?!\d|\s*min)"
ETA = r"(\d+)\s*min"


def unique_options(rows):
    """Prioritise distinct recipes, then variants. Avoid duplicate display names."""
    names, recipes = set(), set()
    main, variants = [], []
    for dish in rows:
        name = dish["name"].casefold()
        if name in names:
            continue
        names.add(name)
        recipe = name.split(" (")[0]
        (variants if recipe in recipes else main).append(dish)
        recipes.add(recipe)
    return main + variants


def begin(state, options, limits, cart, args):
    pool = unique_options(options)
    state["browse"] = {
        "pool": pool,
        "args": dict(args),
        "limits": limits,
        "cart": (cart.get("cart_id"), cart.get("version")),
        "seen": set(),
    }
    return page(state)


def page(state):
    search = state["browse"]
    available = [d for d in search["pool"] if d["id"] not in search["seen"]]
    rows = available[:3]
    state["choices"] = [(d, dict(search["limits"])) for d in rows]
    search["seen"].update(d["id"] for d in rows)
    state["has_more"] = len(available) > 3
    return rows


async def refine(state, choices, q, cart, tool):
    """Return None for a fresh request. Only recognise self-contained refinements."""
    more = MORE.fullmatch(q)
    cost = re.search(COST, q)
    eta = re.search(ETA, q)
    positive, allergies = separate_exclusions(q)
    sort = next(
        (
            term
            for term in (CHEAPER, FASTER, MILDER)
            if re.search(r"\b(?:" + term + r")\b", q)
        ),
        None,
    )
    if not more:
        if not (cost or eta or allergies or sort):
            return None
        rest = re.sub(
            COST + "|" + ETA + r"(?:utes?)?s?|" + CHEAPER + "|" + FASTER + "|" + MILDER,
            " ",
            positive,
        )
        if re.sub(
            r"\b(?:in|show|me|please|thoda|thodi|isse|is se|something|kuch|aur|more|options?|dikhao|only|and|within|under|rupees|rs|bhi|wala|wali|chahiye|ka|se|wale|hai)\b|[ ,₹]",
            "",
            rest,
        ):
            return None
    search = state.get("browse")
    if not search or not choices:
        if more:
            return "What should I look for more of — a dish, cuisine or flavour?"
        return None
    if search["cart"] != (cart.get("cart_id"), cart.get("version")):
        state.pop("browse", None)
        return "Your cart changed. What should I search for with your updated budget?"
    if more:
        rows = page(state)
        if not rows:
            state["choices"] = choices
            return "You’ve seen this shortlist. Pick a number or try a different dish or cuisine."
        return ""
    limits = dict(search["limits"])
    limits["exclude"] = sorted(
        set(limits.get("exclude", [])) | {normalize_allergen(a) for a in allergies}
    )
    qty = limits.get("quantity", 1)
    if cost:
        limits["cap"] = min(limits["cap"], int(cost[1]))
    if eta:
        limits["eta"] = min(limits.get("eta") or 100000, int(eta[1]))
    key = {CHEAPER: "price", FASTER: "eta_minutes", MILDER: "spice_level"}.get(sort)
    args = dict(search["args"])
    if cost:
        args["max_price"] = (limits["cap"] - cart["total_amount"]) // qty
    if eta:
        args["max_eta"] = limits["eta"]
    if allergies:
        args["exclude"] = limits["exclude"]
    if key:
        maximum = {
            "price": "max_price",
            "eta_minutes": "max_eta",
            "spice_level": "max_spice",
        }[key]
        args[maximum] = min(args.get(maximum, 100000), choices[0][0][key] - 1)
        if key == "spice_level":
            args.pop("min_spice", None)
    pool = search["pool"]
    if (
        min(args.get("max_price", 1), args.get("max_eta", 1)) <= 0
        or args.get("max_spice", 0) < 0
    ):
        pool = []
    elif not search["limits"].get("local_only"):
        found = await tool("search_restaurants", **args)
        pool = [
            d
            for r in found["restaurants"]
            if not cart["items"] or r["id"] == cart["restaurant_id"]
            for d in r["matches"]
        ]
    state["search_constraints"] = limits
    rows = []
    for d in pool:
        if key and d[key] >= choices[0][0][key]:
            continue
        if d["price"] * qty + cart["total_amount"] > limits["cap"]:
            continue
        if limits.get("eta") is not None and d["eta_minutes"] > limits["eta"]:
            continue
        if set(map(normalize_allergen, d["allergens"])).intersection(limits["exclude"]):
            continue
        rows.append(d)
    if not rows:
        state.pop("browse", None)
        return "No match in this shortlist with that extra filter. Which other dish should I search for?"
    if key:
        rows.sort(key=lambda d: d[key])
    begin(state, rows, limits, cart, args)
    return ""


def selected_number(q):
    match = re.fullmatch(
        r"(?:(?:add|select|choose|option|number|i want|i'll take) )?(?:the )?(first|second|third|pehla|pehli|pahla|dusra|doosra|dusri|teesra|tisra|1|2|3)(?: (?:one|option|wala|wali|please|add karo|kar do|chahiye))*",
        q,
    )
    if match:
        return next(
            i
            for i, group in enumerate(
                (
                    ("1", "first", "pehla", "pehli", "pahla"),
                    ("2", "second", "dusra", "doosra", "dusri"),
                    ("3", "third", "teesra", "tisra"),
                ),
                1,
            )
            if match[1] in group
        )


def separate_exclusions(text):
    """Remove negated ingredients from the dish text, preserving positive names."""
    excluded = set()
    ingredient = r"(?:tree[ _]nuts?|peanuts?|groundnuts?|dairy|milk|gluten|eggs?|soybean|soya?|shellfish)"

    def remember(match):
        for value in re.findall(ingredient, match[0]):
            excluded.add(normalize_allergen(value))
        return " "

    positive = re.sub(
        r"\b(?:without|no|allergic to|avoid|bina) "
        + ingredient
        + r"(?:\s*(?:,|and|or|aur)\s*"
        + ingredient
        + r")*\b",
        remember,
        text,
    )
    positive = re.sub(r"\b" + ingredient + r"[- ]free\b", remember, positive)
    return " ".join(positive.split()), excluded
