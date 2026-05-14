"""Quick standalone verification of synthetic fallback.

Run:
  set PYTHONPATH=C:\EconoMind
  set ENABLE_VOICE_SEARCH=1
  python app\voice_search\test_execute_search.py

Outputs a JSON list of offers for a sample query without needing the FastAPI server.
"""
from __future__ import annotations
import json
from .query_executor import execute_search

def main():
    offers = execute_search("wireless mouse", intent="cheapest", filters={"sort": "price_asc"}, debug=True)
    print(json.dumps({
        "count": len(offers),
        "sources": {o.get('_meta', {}).get('source'): 1 for o in offers},
        "sample": offers[:2],
    }, indent=2))

if __name__ == "__main__":
    main()