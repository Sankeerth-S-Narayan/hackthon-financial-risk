"""
main.py — FastAPI backend
Endpoints:
  GET  /health       → liveness check
  GET  /analyze      → load CSV → MiniMax → graph JSON  (full pipeline)
  GET  /graph        → return cached graph (skip LLM if already scored)
  POST /rescore      → force re-score all transactions
"""
import os
from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from db    import load_transactions
from llm   import score_transactions
from graph import build_graph

app = FastAPI(title="Fraud Risk API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # tighten in production
    allow_methods=["*"],
    allow_headers=["*"],
)

# simple in-memory cache — replace with Redis / Supabase later
_cache: dict | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/analyze")
def analyze(force: bool = False):
    """
    Full pipeline:
      1. Load transactions from CSV (or Supabase)
      2. Score with risk_score / risk_category / risk_factors
      3. Return flat JSON array of all transactions

    Pass ?force=true to bypass cache.
    """
    global _cache
    if _cache and not force:
        return _cache["flat"]

    try:
        rows   = load_transactions()
        scored = score_transactions(rows)
        graph  = build_graph(scored)
        _cache = {"flat": scored, "graph": graph}
        return scored
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/graph")
def graph_cached():
    """Return graph JSON (nodes + relationships) for visualization."""
    if _cache is None:
        raise HTTPException(
            status_code=404,
            detail="No data yet. Call /analyze first."
        )
    return _cache["graph"]


@app.post("/rescore")
def rescore():
    """Force re-score — clears cache and re-runs full pipeline."""
    global _cache
    _cache = None
    return analyze(force=True)
