"""
db.py — data layer
Uses Supabase when SUPABASE_URL + SUPABASE_KEY are set, otherwise falls back to CSV.
"""
import os
import csv
from pathlib import Path

CSV_PATH = Path(__file__).parent.parent / "transactions_updated.csv"

_supabase_client = None


def _get_supabase():
    global _supabase_client
    if _supabase_client is None:
        from supabase import create_client
        _supabase_client = create_client(
            os.environ["SUPABASE_URL"],
            os.environ["SUPABASE_KEY"],
        )
    return _supabase_client


def _use_supabase() -> bool:
    return bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_KEY"))


def load_transactions() -> list[dict]:
    """Return all transactions as a list of dicts (Supabase or CSV)."""
    if _use_supabase():
        res = _get_supabase().table("transactions").select("*").execute()
        return res.data

    rows = []
    with open(CSV_PATH, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            clean = {k.strip(): v.strip() for k, v in row.items() if k}
            rows.append(clean)
    return rows
