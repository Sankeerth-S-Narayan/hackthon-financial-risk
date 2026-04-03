"""
llm.py — Rule-based risk scoring (instant, deterministic).
Produces: risk_score (0-100), risk_category, risk_factors.
"""
import json

_FAMILIAR_MERCHANTS = {
    "uber", "lyft", "starbucks", "mcdonald's", "mcdonalds", "amazon",
    "walmart", "target", "apple", "google", "netflix", "spotify",
    "chevron", "shell", "bp", "kfc", "subway", "chipotle", "doordash",
    "delta", "united airlines", "southwest", "american airlines",
}


def _safe_float(val) -> float:
    try:
        return float(str(val).replace(",", "").strip())
    except (ValueError, TypeError):
        return 0.0


def _score_one(t: dict) -> tuple[int, str, list[str]]:
    amount       = _safe_float(t.get("amount", 0))
    abs_amt      = abs(amount)
    is_debit     = str(t.get("is_debit", "1")).strip() in ("1", "true", "True")
    is_online    = str(t.get("payment_channel", "")).lower() == "online"
    pending      = str(t.get("pending", "0")).strip() in ("1", "true", "True")
    category     = str(t.get("category_primary", "")).upper()
    days_to_post = _safe_float(t.get("days_to_post", 0))
    merchant_raw = (t.get("merchant_name", "") or t.get("name", "") or "").lower()
    is_familiar  = any(m in merchant_raw for m in _FAMILIAR_MERCHANTS)

    score   = 0
    factors = []

    # base score from amount
    if abs_amt < 20:
        score += 10; factors.append("Small transaction amount")
    elif abs_amt < 100:
        score += 15; factors.append("Reasonable transaction amount")
    elif abs_amt < 500:
        score += 25; factors.append("Moderate transaction amount")
    elif abs_amt < 1000:
        score += 40; factors.append("Large transaction amount")
    elif abs_amt < 5000:
        score += 60; factors.append("Very large transaction amount")
    else:
        score += 80; factors.append("Exceptionally large transaction amount")

    # merchant
    if is_familiar:
        score = max(score - 5, 5); factors.append("Familiar merchant")
    elif not merchant_raw:
        score += 5; factors.append("Unknown merchant")

    # category
    if category in ("TRANSFER_IN", "TRANSFER_OUT", "TRANSFER"):
        score += 15; factors.append("Transfer transaction type")
    elif category == "LOAN_PAYMENTS":
        score += 20; factors.append("Loan payment detected")
    elif category in ("FOOD_AND_DRINK", "TRANSPORTATION", "PERSONAL_CARE"):
        score = max(score - 5, 5)
        factors.append(f"Common {category.lower().replace('_', ' ')} category")

    # channel signals
    if is_online and abs_amt > 300:
        score += 10; factors.append("High-value online transaction")
    if pending and abs_amt > 500:
        score += 15; factors.append("Large pending transaction")
    if days_to_post > 3:
        score += 10; factors.append(f"Delayed settlement ({int(days_to_post)} days)")
    if not is_debit and abs_amt > 200:
        score += 20; factors.append("Large refund or incoming transfer")

    score = min(score, 100)
    if score >= 70:
        cat_label = "High_Risk"
    elif score >= 40:
        cat_label = "Medium_Risk"
    else:
        cat_label = "Low_Risk"

    return score, cat_label, factors


def score_transactions(transactions: list[dict]) -> list[dict]:
    result = []
    for t in transactions:
        risk_score, risk_category, risk_factors = _score_one(t)
        result.append({
            **t,
            "risk_score":    risk_score,
            "risk_category": risk_category,
            "risk_factors":  json.dumps(risk_factors),
            "risk":          "risk" if risk_score >= 70 else ("watch" if risk_score >= 40 else "trusted"),
            "risk_summary":  risk_factors[0] if risk_factors else "",
        })
    return result
