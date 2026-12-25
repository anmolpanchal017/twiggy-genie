"""One live, read-only language model check. No account or order needed."""
import asyncio
import os
from dotenv import load_dotenv
from genie.agent import interpret

if __name__ == "__main__":
    load_dotenv()
    if not all(os.getenv(k) for k in ("GENIE_URL", "GENIE_MODEL", "GENIE_KEY")):
        raise SystemExit("Missing GENIE_URL, GENIE_MODEL or GENIE_KEY")
    filters = asyncio.run(interpret("Find spicy paneer under 300 rupees within 30 minutes"))
    if not filters:
        raise SystemExit("No usable search filters. Check the model ID and provider access.")
    print("Search filters:", filters)
    if not (filters.get("query") == "paneer" and filters.get("min_spice",0)>=3
            and filters.get("max_price")==300 and filters.get("max_eta")==30):
        raise SystemExit("The provider replied, but the search filters differed from expected.")
    print("PASS: structured food search")
