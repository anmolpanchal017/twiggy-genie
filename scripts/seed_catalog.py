
import json
from pathlib import Path

from backend.app.db.supabase import get_admin_client


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data" / "raw"
BATCH_SIZE = 200


def load_json(filename: str) -> list[dict]:
    files = list(DATA_DIR.rglob(filename))

    if not files:
        raise FileNotFoundError(
            f"{filename} not found in {DATA_DIR}"
        )

    if len(files) > 1:
        raise ValueError(f"Multiple copies of {filename} found.")

    with files[0].open("r", encoding="utf-8") as file:
        records = json.load(file)

    if not isinstance(records, list):
        raise ValueError(f"{filename} must contain a JSON list.")

    print(f"[LOADED] {filename}: {len(records)} records")

    return records


def validate_dataset(restaurants: list, dishes: list):
    restaurant_ids = {item["id"] for item in restaurants}
    dish_ids = {item["id"] for item in dishes}

    if len(restaurants) != 120:
        raise ValueError("Expected exactly 120 restaurants.")

    if len(dishes) != 3000:
        raise ValueError("Expected exactly 3000 dishes.")

    if len(restaurant_ids) != len(restaurants):
        raise ValueError("Duplicate restaurant IDs found.")

    if len(dish_ids) != len(dishes):
        raise ValueError("Duplicate dish IDs found.")

    for dish in dishes:
        if dish["restaurant_id"] not in restaurant_ids:
            raise ValueError(
                f"Invalid restaurant reference: {dish['id']}"
            )

        if not isinstance(dish["allergens"], list):
            raise ValueError(
                f"Invalid allergens format: {dish['id']}"
            )

    print("[SUCCESS] Dataset validation passed.")


def seed_table(client, table_name: str, records: list):
    total = len(records)

    print(f"\n[SEEDING] {table_name}")

    for start in range(0, total, BATCH_SIZE):
        batch = records[start:start + BATCH_SIZE]

        client.table(table_name).upsert(
            batch,
            on_conflict="id"
        ).execute()

        completed = min(start + BATCH_SIZE, total)

        print(
            f"  {completed}/{total} records processed "
            f"({completed / total * 100:.1f}%)"
        )

    print(f"[SUCCESS] {table_name} seeded.")


def verify_database(client):
    print("\n[VERIFYING DATABASE]")

    expected_counts = {
        "restaurants": 120,
        "dishes": 3000,
    }

    for table, expected in expected_counts.items():
        response = (
            client.table(table)
            .select("id", count="exact")
            .limit(1)
            .execute()
        )

        actual = response.count

        print(f"{table}: {actual}/{expected}")

        if actual != expected:
            raise ValueError(
                f"Unexpected record count in {table}"
            )

    print("[SUCCESS] Database record counts verified.")


def main():
    print("=" * 50)
    print("TWIGGY GENIE - DATASET SEEDING")
    print("=" * 50)

    try:
        restaurants = load_json("restaurants.json")
        dishes = load_json("dishes.json")

        validate_dataset(restaurants, dishes)

        client = get_admin_client()

        seed_table(client, "restaurants", restaurants)
        seed_table(client, "dishes", dishes)

        verify_database(client)

        print("\n[SUCCESS] Dataset seeding completed.")

    except Exception as exc:
        print(f"\n[FAILED] {type(exc).__name__}: {exc}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
