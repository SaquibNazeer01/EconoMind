# Example: Real-world product search using RapidAPI (Price Comparison API)
# You need to sign up at https://rapidapi.com/ and get an API key for a product search API.
# Replace 'YOUR_RAPIDAPI_KEY' with your actual key.

import requests
from typing import List, Dict

RAPIDAPI_KEY = '9ef65a1842msh3034d4bd21357d2p11b424jsned932c3e0b98'  # User's RapidAPI key
RAPIDAPI_HOST = 'pricely-search-and-compare-products.p.rapidapi.com'  # Example host

# You can use other product search APIs from RapidAPI as well.
def search_products(product_name: str, budget: float, max_results: int = 10) -> List[Dict]:
    url = f"https://{RAPIDAPI_HOST}/search/{product_name}"
    headers = {
        'X-RapidAPI-Key': RAPIDAPI_KEY,
        'X-RapidAPI-Host': RAPIDAPI_HOST
    }
    try:
        resp = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"RapidAPI error: {e}")
        return []
    # Parse and filter results
    results = []
    for item in data.get('products', []):
        price = float(item.get('price', 0))
        if price <= budget:
            results.append({
                'name': item.get('title', ''),
                'price': price,
                'review_score': float(item.get('rating', 0)),
                'url': item.get('url', ''),
                'image': item.get('image', '')
            })
    # Sort by review_score desc, then price asc
    results.sort(key=lambda x: (-x['review_score'], x['price']))
    return results[:max_results]
