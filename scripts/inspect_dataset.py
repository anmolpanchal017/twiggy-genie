
import json
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data" / "raw"


def inspect_dataset():
    print("=" * 60)
    print("TWIGGY GENIE - DATASET INSPECTION")
    print("=" * 60)

    files = sorted(DATA_DIR.rglob("*"))

    for file in files:
        if not file.is_file():
            continue

        print(f"\nFile: {file.relative_to(DATA_DIR)}")
        print("-" * 60)

        try:
            if file.suffix.lower() == ".json":
                with file.open("r", encoding="utf-8-sig") as f:
                    data = json.load(f)

                print(f"Data type: {type(data).__name__}")

                if isinstance(data, list):
                    print(f"Total records: {len(data)}")

                    if data:
                        print("Sample record:")
                        print(json.dumps(
                            data[0],
                            indent=2,
                            ensure_ascii=False
                        ))

                elif isinstance(data, dict):
                    print("Top-level keys:", list(data.keys()))

                    for key, value in data.items():
                        if isinstance(value, list):
                            print(f"{key}: {len(value)} records")

                            if value:
                                print(json.dumps(
                                    value[0],
                                    indent=2,
                                    ensure_ascii=False
                                ))

            elif file.suffix.lower() == ".csv":
                df = pd.read_csv(file)

                print(f"Total rows: {len(df)}")
                print(f"Total columns: {len(df.columns)}")

                print("\nColumns:")
                print(df.dtypes.to_string())

                print("\nMissing values:")
                print(df.isnull().sum().to_string())

                print("\nDuplicate rows:")
                print(df.duplicated().sum())

                print("\nSample record:")
                print(df.head(1).to_string(index=False))

            elif file.suffix.lower() in {".md", ".txt"}:
                print(file.read_text(encoding="utf-8-sig"))

            else:
                print("Skipping unsupported file type.")

        except Exception as error:
            print(f"Error: {error}")


if __name__ == "__main__":
    inspect_dataset()
