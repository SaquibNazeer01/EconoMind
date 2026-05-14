# utils/product_search.py
import requests
from typing import List, Dict

# Example: Use FakeStoreAPI for demo (https://fakestoreapi.com/)
# In production, replace with Amazon, Flipkart, or other real APIs

def search_products(product_name: str, budget: float, max_results: int = 10) -> List[Dict]:
    url = f"https://fakestoreapi.com/products"
    try:
        resp = requests.get(url, timeout=5)
        resp.raise_for_status()
        products = resp.json()
    except Exception:
        return []
    # Filter by name and budget
    filtered = [
        {
            "name": p["title"],
            "price": float(p["price"]),
            "review_score": float(p.get("rating", {}).get("rate", 0)),
            "url": p["image"]
        }
        for p in products
        if product_name.lower() in p["title"].lower() and float(p["price"]) <= budget
    ]
    # Sort by review_score desc, then price asc
    filtered.sort(key=lambda x: (-x["review_score"], x["price"]))
    return filtered[:max_results]
