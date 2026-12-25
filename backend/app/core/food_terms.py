"""Catalogue categories match actual dish names, independent of restaurant cuisine."""

import re

CATEGORIES = {
    "desserts": re.compile(r"rasmalai|custard|gulab jamun|brownie|chikki", re.I),
    "snacks": re.compile(r"chaat|vada|puri|pav|dabeli|roll|manchurian", re.I),
    "light meals": re.compile(r"salad|idli|bowl|khichdi|upma|sprouts", re.I),
}
ALIASES = {
    "desserts": r"sweets?|sweet dishes|sweet dish|desserts?|desert|deserts|dessart|mithai|mithaai|meetha|mitha|meethi|mithi|मीठा|मिठाई",
    "snacks": r"snacks?|nashta|nasta|quick bites?|snak|नाश्ता",
    "light meals": r"light food|light meals?|halka|halka phulka|healthy food",
}


def food_category(text):
    for category, words in ALIASES.items():
        if re.search(r"\b(?:" + words + r")\b", text, re.I):
            return category
    return None


def canonical_query(query):
    if not query:
        return None
    for category, words in ALIASES.items():
        if re.fullmatch(words, query, re.I):
            return category
    return query
