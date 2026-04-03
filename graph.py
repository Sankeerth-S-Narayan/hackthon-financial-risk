"""
graph.py — shapes scored transaction rows into the graph JSON format.

Output:
{
  scope, selfAccount, counterparties,
  transactions (with signalTier),
  merchants, categories,
  relationships
}
"""
from collections import defaultdict


RISK_TO_SIGNAL = {
    "trusted": "trusted",
    "watch":   "watch",
    "risk":    "risk",
}


def build_graph(rows: list[dict]) -> dict:
    # ── collect unique entities ────────────────────────────────────────────
    accounts:    dict[str, dict] = {}   # account_id → props
    merchants:   dict[str, dict] = {}   # merchant_name → props
    categories:  dict[str, dict] = {}   # category_primary → props
    txn_nodes:   list[dict]      = []
    relationships: list[dict]    = []
    rel_id = 0

    def next_rel():
        nonlocal rel_id
        rel_id += 1
        return f"rel_{rel_id}"

    for t in rows:
        acct_id   = t.get("account_id", "")
        acct_name = t.get("account_name", "")
        acct_type = t.get("account_type", "")
        acct_sub  = t.get("account_subtype", "")
        holder    = t.get("holder_category", "")
        txn_id    = t.get("transaction_id", "")
        merchant  = t.get("merchant_name", "") or t.get("name", "")
        cat       = t.get("category_primary", "")
        amount    = t.get("amount", "0")
        risk      = t.get("risk", "trusted")
        risk_sum  = t.get("risk_summary", "")
        signal    = RISK_TO_SIGNAL.get(risk, "trusted")

        # format amount with sign
        try:
            amt_f   = float(amount)
            amt_str = f"${abs(amt_f):,.2f}"
        except Exception:
            amt_str = amount

        # Account node
        if acct_id and acct_id not in accounts:
            accounts[acct_id] = {
                "id":          f"n_acc_{len(accounts)+1}",
                "account_id":  acct_id,
                "label":       acct_name or acct_id,
                "type":        acct_type,
                "subtype":     acct_sub,
                "holder":      holder,
                "role":        "self",
            }

        # Transaction node
        n_txn_id = f"n_txn_{txn_id[:8]}"
        txn_nodes.append({
            "id":             n_txn_id,
            "transaction_id": txn_id,
            "amount":         amt_str,
            "signalTier":     signal,
            "risk_summary":   risk_sum,
            "date":           t.get("date", ""),
            "merchant":       merchant,
            "category":       cat,
            "payment_channel": t.get("payment_channel", ""),
            "pending":        t.get("pending", "0"),
        })

        # Merchant node
        if merchant and merchant not in merchants:
            mid = f"MER-{abs(hash(merchant)) % 9999:04d}"
            merchants[merchant] = {
                "id":                f"n_mer_{len(merchants)+1}",
                "merchant_entity_id": mid,
                "label":             merchant,
            }

        # Category node
        if cat and cat not in categories:
            categories[cat] = {
                "id":          f"n_cat_{len(categories)+1}",
                "category_id": f"CAT-{cat}",
                "label":       cat,
            }

        # Relationships
        acct_node_id = accounts[acct_id]["id"] if acct_id in accounts else None

        if acct_node_id:
            relationships.append({
                "id":     next_rel(),
                "type":   "MADE",
                "source": acct_node_id,
                "target": n_txn_id,
            })

        if merchant and merchant in merchants:
            relationships.append({
                "id":     next_rel(),
                "type":   "AT",
                "source": n_txn_id,
                "target": merchants[merchant]["id"],
            })

        if cat and cat in categories:
            relationships.append({
                "id":     next_rel(),
                "type":   "CATEGORIZED_AS",
                "source": n_txn_id,
                "target": categories[cat]["id"],
            })

    # ── TRANSFERS_TO: accounts that send to other accounts ─────────────────
    transfer_txns = [t for t in rows if "TRANSFER" in t.get("category_primary", "")]
    seen_transfer_pairs: set[tuple] = set()

    acct_list = list(accounts.values())
    if len(acct_list) >= 2:
        for t in transfer_txns:
            src_id = accounts.get(t.get("account_id", ""), {}).get("id")
            # pick a counterparty account (different type)
            for other in acct_list:
                if other["id"] != src_id:
                    pair = (src_id, other["id"])
                    if pair not in seen_transfer_pairs:
                        seen_transfer_pairs.add(pair)
                        relationships.append({
                            "id":     next_rel(),
                            "type":   "TRANSFERS_TO",
                            "source": src_id,
                            "target": other["id"],
                        })
                    break

    # ── shape final response ───────────────────────────────────────────────
    acc_values  = list(accounts.values())
    self_acct   = acc_values[0] if acc_values else {}
    counterparties = [
        {"id": a["id"], "account_id": f"Linked · •••{a.get('label','')[-4:]}", "role": "counterparty"}
        for a in acc_values[1:]
    ]

    return {
        "scope": "all_my_activity",
        "selfAccount": {
            "id":         self_acct.get("id", "n_acc_1"),
            "account_id": self_acct.get("label", "Your account"),
            "role":       "self",
        },
        "counterparties": counterparties,
        "transactions":   txn_nodes,
        "merchants":      list(merchants.values()),
        "categories":     list(categories.values()),
        "relationships":  relationships,

        # summary stats (bonus, useful for frontend dashboard)
        "summary": {
            "total":   len(txn_nodes),
            "trusted": sum(1 for t in txn_nodes if t["signalTier"] == "trusted"),
            "watch":   sum(1 for t in txn_nodes if t["signalTier"] == "watch"),
            "risk":    sum(1 for t in txn_nodes if t["signalTier"] == "risk"),
        },
    }
