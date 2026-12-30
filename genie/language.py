"""Deterministic food vocabulary. Never translate approval or purchase verbs."""

import re

HINDI = {
    "मीठा": "sweet",
    "मीठी": "sweet",
    "मिठाई": "desserts",
    "नाश्ता": "snacks",
    "नाश्ते": "snacks",
    "दिखाओ": "dikhao",
    "बताओ": "batao",
    "दूध": "milk",
    "अंडा": "egg",
    "अंडे": "egg",
    "एलर्जी": "allergy",
    "से": "se",
    "सस्ता": "sasta",
    "सस्ते": "saste",
    "जल्दी": "jaldi",
    "विकल्प": "options",
}
SPICE = r"(?:spicy|teekh[aei]|tikh[aei])"


def normalize(q):
    q = q.replace("’", "'").strip("।")
    q = re.sub(r"[\u0900-\u0963]+", lambda m: HINDI.get(m[0], m[0]), q)
    q = re.sub(r"\b(?:nhi|nahin|nai)\b", "nahi", q)
    q = re.sub(
        rf"\b(?:(?:non|no|not|bina)[ -]+{SPICE}|{SPICE} (?:nahi|kam)|kam (?:spicy|tikha))\b",
        "mild",
        q,
    )
    q = re.sub(r"\b(?:tikhe|tikhi|teekhi|teekhe)\b", "teekha", q)
    q = re.sub(
        r"\b(peanuts?|groundnuts?|milk|dairy|soy|eggs?|gluten|shellfish|tree nuts?) se allergy\b",
        r"without \1",
        q,
    )
    q = re.sub(r"\b(?:under|below|within|budget|upto|up to|max|less than)\s*₹", "₹", q)
    q = re.sub(r"\bno spice\b", "mild", q)
    q = re.sub(r"₹\s*(\d+)", r"under \1", q)
    return q


def browse_request(q):
    if re.search(r"\b(?:order|add|swap|replace|get me|mangwao)\b", q):
        return False
    return bool(
        re.search(
            r"\b(?:kya|khana hai|options?|only|sirf|spicy|teekha|tikha|mild|what about|dikhao|batao|allergy)\b",
            q,
        )
    )


def blocked(q, positive):
    # Known ingredient exclusions have already been removed from positive.
    # Don't mistake an excluded recipe for a positive order.
    return bool(
        re.search(
            r"\b(?:don't|dont|do not|never|mat|मत|नहीं|नही|avoid|without|no|not|except|bina)\b",
            positive,
        )
        or re.search(r"\bnahi\b", positive)
        and not re.search(r"samajh nahi aa", q)
    )
