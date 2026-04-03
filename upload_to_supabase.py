"""
One-time script: reads transactions_updated.csv and upserts all rows into Supabase.
Run once: python upload_to_supabase.py
"""
import os, csv
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]
CSV_PATH     = Path(__file__).parent.parent / "transactions_updated.csv"

# columns that should be numbers (empty string → None)
NUMERIC_COLS = {
    "amount", "is_debit", "pending",
    "account_balance_current", "account_balance_available",
    "account_credit_limit", "days_to_post",
    "risk_score",
}

def clean(row: dict) -> dict:
    out = {}
    for k, v in row.items():
        k = k.strip()
        v = v.strip() if isinstance(v, str) else v
        if not k:
            continue
        if k in NUMERIC_COLS:
            try:
                out[k] = float(v) if v != "" else None
            except ValueError:
                out[k] = None
        else:
            out[k] = v if v != "" else None
    return out


def main():
    client = create_client(SUPABASE_URL, SUPABASE_KEY)

    rows = []
    with open(CSV_PATH, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            rows.append(clean(row))

    print(f"Uploading {len(rows)} rows to Supabase...")

    # upsert in batches of 100
    batch_size = 100
    for i in range(0, len(rows), batch_size):
        batch = rows[i:i + batch_size]
        client.table("transactions").upsert(batch).execute()
        print(f"  uploaded rows {i+1}–{min(i+batch_size, len(rows))}")

    print("Done!")

if __name__ == "__main__":
    main()
