"""High-performance product search provider architecture.

Order of resolution for a query:
  1. External API providers (if credentials present) – fastest & structured.
  2. Lightweight HTML scrapers (existing synchronous functions).
  3. Optional Selenium fallback (disabled by default for speed).

Environment variables:
  SERPAPI_KEY                -> Enables SerpAPI Google Shopping provider when set.
  PRODUCT_API_ENABLE_SERPAPI -> '1' to attempt SerpAPI (default: enabled if key present).
  ECOM_DISABLE_SELENIUM      -> '1' to skip Selenium (recommended for speed).
  PRODUCT_SEARCH_TIMEOUT     -> Per-provider soft timeout (seconds, default 5).
  PRODUCT_AGGREGATE_MAX_WORKERS -> Concurrency cap (default 6).
  PRODUCT_CACHE_TTL          -> Seconds; aggregated result cache TTL (default 60).

All providers return list[dict] with standardized fields:
  name, price, link, vendor/platform, image?, rating?, review_count?, discount?, discount_percent?

The aggregator consolidates, dedupes by link, and merges partial fields.
"""

from __future__ import annotations

import os
import time
import threading
import requests
from typing import List, Dict, Optional, Sequence, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import OrderedDict
from urllib.parse import urlparse

try:
    from .my_platform_scraper import (
        scrape_amazon,
        scrape_flipkart,
        scrape_meesho,
        scrape_jiomart,
        scrape_croma,
        scrape_reliance,
        scrape_tatacliq,
        search_all_platforms,  # legacy aggregator
        _normalize_number,
    )
except Exception:
    # In case relative import path changes
    from app.services.my_platform_scraper import (
        scrape_amazon,
        scrape_flipkart,
        scrape_meesho,
        scrape_jiomart,
        scrape_croma,
        scrape_reliance,
        scrape_tatacliq,
        search_all_platforms,
        _normalize_number,
    )

class _LRUTTLCache:
    """Tiny thread-safe LRU + TTL cache for aggregated search results.

    Stores only non-empty values. Keys are (qkey, plats_key).
    """

    def __init__(self, maxsize: int = 128, ttl: int = 60) -> None:
        self.maxsize = maxsize
        self.ttl = ttl
        self._lock = threading.Lock()
        self._data: "OrderedDict[Tuple[str, Tuple[str, ...]], Tuple[float, List[Dict]]]" = OrderedDict()

    def get(self, key: Tuple[str, Tuple[str, ...]]) -> Optional[List[Dict]]:
        now = time.time()
        with self._lock:
            entry = self._data.get(key)
            if not entry:
                return None
            ts, val = entry
            if now - ts >= self.ttl:
                # expired
                self._data.pop(key, None)
                return None
            # mark as recently used
            self._data.move_to_end(key, last=True)
            return val

    def set(self, key: Tuple[str, Tuple[str, ...]], val: List[Dict]) -> None:
        if not val:
            return
        now = time.time()
        with self._lock:
            self._data[key] = (now, val)
            self._data.move_to_end(key, last=True)
            # evict LRU if capacity exceeded
            while len(self._data) > self.maxsize:
                self._data.popitem(last=False)


_CACHE_TTL_DEFAULT = 60
def _cache_ttl() -> int:
    try:
        return int(os.environ.get('PRODUCT_CACHE_TTL', str(_CACHE_TTL_DEFAULT)))
    except Exception:
        return _CACHE_TTL_DEFAULT

def _cache_maxsize() -> int:
    try:
        return int(os.environ.get('PRODUCT_CACHE_MAXSIZE', '128'))
    except Exception:
        return 128

_CACHE = _LRUTTLCache(maxsize=_cache_maxsize(), ttl=_cache_ttl())
_CACHE_LOCK = threading.Lock()

def _provider_timeout() -> float:
    try:
        return float(os.environ.get('PRODUCT_SEARCH_TIMEOUT', '4'))
    except Exception:
        return 4.0

def _max_workers() -> int:
    try:
        return int(os.environ.get('PRODUCT_AGGREGATE_MAX_WORKERS', '8'))
    except Exception:
        return 8

def _total_budget_sec() -> float:
    try:
        return float(os.environ.get('PRODUCT_TOTAL_BUDGET', '3'))
    except Exception:
        return 3.0

# ------------------ Platform allowlist & normalization ------------------
_DEFAULT_ALLOWED = {"amazon", "flipkart", "jiomart", "meesho", "croma", "reliancedigital", "tatacliq", "myntra", "ajio"}
_ALLOWED_DOMAINS = {
    "amazon": ["amazon.in", "amazon.com"],
    "flipkart": ["flipkart.com"],
    "jiomart": ["jiomart.com"],
    "meesho": ["meesho.com"],
    "croma": ["croma.com"],
    "reliancedigital": ["reliancedigital.in"],
    "tatacliq": ["tatacliq.com"],
    "myntra": ["myntra.com"],
    "ajio": ["ajio.com"],
    # global
    "walmart": ["walmart.com"],
    "bestbuy": ["bestbuy.com"],
    "target": ["target.com"],
    "ebay": ["ebay.com"],
    "nike": ["nike.com"],
    "adidas": ["adidas.com"],
}

def _allowed_platforms() -> set:
    """Retained for compatibility, but we no longer hard-filter by allowlist.
    If ECOM_ALLOWED_PLATFORMS is set, it will be used for optional downstream filtering.
    """
    raw = os.environ.get("ECOM_ALLOWED_PLATFORMS")
    if not raw:
        return set(_DEFAULT_ALLOWED)
    try:
        vals = [t.strip().lower() for t in raw.split(',') if t.strip()]
        return set(vals) if vals else set(_DEFAULT_ALLOWED)
    except Exception:
        return set(_DEFAULT_ALLOWED)

def _normalize_platform_name(vendor_or_source: Optional[str], link: Optional[str]) -> Optional[str]:
    s = (vendor_or_source or '').lower().strip()
    # quick vendor/source checks
    if any(tok in s for tok in ("amazon", "amazon.in")):
        return "amazon"
    if "flipkart" in s:
        return "flipkart"
    if "walmart" in s:
        return "walmart"
    if "bestbuy" in s:
        return "bestbuy"
    if "target" in s:
        return "target"
    if "ebay" in s:
        return "ebay"
    if "nike" in s:
        return "nike"
    if "adidas" in s:
        return "adidas"
    # derive from link domain
    try:
        if link:
            netloc = urlparse(link).netloc.lower()
            if netloc.endswith("amazon.in") or netloc.endswith("amazon.com"):
                return "amazon"
            if netloc.endswith("flipkart.com"):
                return "flipkart"
            if netloc.endswith("jiomart.com"):
                return "jiomart"
            if netloc.endswith("meesho.com"):
                return "meesho"
            if netloc.endswith("croma.com"):
                return "croma"
            if netloc.endswith("reliancedigital.in"):
                return "reliancedigital"
            if netloc.endswith("tatacliq.com"):
                return "tatacliq"
            if netloc.endswith("myntra.com"):
                return "myntra"
            if netloc.endswith("ajio.com"):
                return "ajio"
            if netloc.endswith("walmart.com"):
                return "walmart"
            if netloc.endswith("bestbuy.com"):
                return "bestbuy"
            if netloc.endswith("target.com"):
                return "target"
            if netloc.endswith("ebay.com"):
                return "ebay"
            if netloc.endswith("nike.com"):
                return "nike"
            if netloc.endswith("adidas.com"):
                return "adidas"
    except Exception:
        pass
    return None

def _link_allowed_for_platform(link: Optional[str], platform_norm: Optional[str]) -> bool:
    if not link or not platform_norm:
        return False
    try:
        netloc = urlparse(link).netloc.lower()
        domains = _ALLOWED_DOMAINS.get(platform_norm, [])
        return any(netloc.endswith(d) for d in domains)
    except Exception:
        return False

# ------------------ External API Providers ------------------
def provider_serpapi_google_shopping(query: str) -> List[Dict]:
    """Use SerpAPI Google Shopping results (if SERPAPI_KEY present).
    Returns structured offers including price, image, link, vendor, and currency hints.
    """
    key = os.environ.get('SERPAPI_KEY')
    if not key:
        return []
    if os.environ.get('PRODUCT_API_ENABLE_SERPAPI', '1') != '1':
        return []
    try:
        params = {
            'engine': 'google_shopping',
            'q': query,
            'api_key': key,
            # Bias results to India
            'gl': 'in',
            'hl': 'en',
            'google_domain': 'google.co.in',
            'location': 'India',
            # Try to fetch more items for filtering
            'num': 100,
        }
        resp = requests.get('https://serpapi.com/search.json', params=params, timeout=_provider_timeout())
        if resp.status_code != 200:
            return []
        data = resp.json()
        products = data.get('shopping_results', []) or []
        offers: List[Dict] = []
        for p in products[:10]:  # cap early for speed
            try:
                name = p.get('title') or p.get('product_title')
                price_text = p.get('price') or p.get('price_str') or None
                price_raw = p.get('extracted_price') if isinstance(p.get('extracted_price'), (int, float)) else price_text
                price_val = None
                currency = None
                if isinstance(price_raw, (int, float)):
                    price_val = float(price_raw)
                if isinstance(price_text, str):
                    import re
                    # Detect currency from text
                    if '$' in price_text or 'USD' in price_text.upper():
                        currency = 'USD'
                    elif '₹' in price_text or 'INR' in price_text.upper():
                        currency = 'INR'
                    m = re.search(r'([\d,]+(?:\.\d+)?)', price_text)
                    if m and price_val is None:
                        try:
                            price_val = float(m.group(1).replace(',', ''))
                        except Exception:
                            pass
                link = p.get('link') or p.get('product_link')
                vendor = p.get('source') or p.get('merchant') or 'Online'
                image = p.get('thumbnail') or p.get('image')
                # Infer currency from domain if not detected
                if not currency and isinstance(link, str):
                    try:
                        from urllib.parse import urlparse
                        dom = urlparse(link).netloc.lower()
                        if dom.endswith('.in') or any(x in dom for x in ['amazon.in','flipkart.com','myntra.com','ajio.com','reliancedigital.in','croma.com','tatacliq.com','nykaa.com']):
                            currency = 'INR'
                        elif any(x in dom for x in ['walmart.com','bestbuy.com','target.com','newegg.com','bhphotovideo.com','costco.com','ebay.com']):
                            currency = 'USD'
                    except Exception:
                        pass
                if name and price_val and link:
                    # Map SerpAPI 'reviews' to 'review_count' and ensure integer
                    review_count = p.get('reviews')
                    if review_count is not None:
                        try:
                            review_count = int(str(review_count).replace(',', ''))
                        except Exception:
                            pass
                    offers.append({
                        'vendor': vendor,
                        'platform': vendor,
                        'name': name,
                        'price': price_val,
                        'link': link,
                        'image': image,
                        'price_raw': price_text if isinstance(price_text, str) else None,
                        'currency': currency,
                        'rating': p.get('rating'),
                        'review_count': review_count,
                        'discount': None,
                        'discount_percent': None,
                    })
            except Exception:
                continue
        return offers
    except Exception:
        return []

def provider_rapidapi_generic(query: str) -> List[Dict]:
    """Generic RapidAPI product search provider.

    Expects env vars:
      RAPIDAPI_KEY : required to enable
      RAPIDAPI_HOST: X-RapidAPI-Host header
      RAPIDAPI_URL : full base URL (e.g. https://example.p.rapidapi.com/search)
      PRODUCT_API_ENABLE_RAPIDAPI : '1' to enable (default enabled if key+host+url present)

    The endpoint is expected to accept a 'q' or 'query' parameter; we try both.
    Normalization is heuristic; adjust mapping logic based on actual provider schema.
    """
    key = os.environ.get('RAPIDAPI_KEY')
    host = os.environ.get('RAPIDAPI_HOST')
    base_url = os.environ.get('RAPIDAPI_URL')
    if not (key and host and base_url):
        return []
    if os.environ.get('PRODUCT_API_ENABLE_RAPIDAPI', '1') != '1':
        return []
    try:
        params_candidates = [
            {'q': query},
            {'query': query},
        ]
        headers = {
            'X-RapidAPI-Key': key,
            'X-RapidAPI-Host': host,
        }
        timeout = _provider_timeout()
        offers: List[Dict] = []
        for params in params_candidates:
            try:
                r = requests.get(base_url, headers=headers, params=params, timeout=timeout)
                if r.status_code != 200:
                    continue
                data = r.json()
                # Try multiple paths for product arrays
                candidates = []
                if isinstance(data, list):
                    candidates = data
                elif isinstance(data, dict):
                    # common keys
                    for k in ('products','results','items','data','search_results'):
                        v = data.get(k)
                        if isinstance(v, list) and v:
                            candidates = v
                            break
                if not candidates:
                    continue
                for p in candidates[:15]:
                    try:
                        name = p.get('title') or p.get('name') or p.get('product_title')
                        link = p.get('link') or p.get('url') or p.get('product_url')
                        price_raw = p.get('price') or p.get('price_value') or p.get('current_price') or p.get('sale_price')
                        price_val = None
                        if isinstance(price_raw, (int, float)):
                            price_val = float(price_raw)
                        elif isinstance(price_raw, str):
                            import re
                            m = re.search(r'(?:₹|INR)?\s*([\d,]+(?:\.\d+)?)', price_raw)
                            if m:
                                try:
                                    price_val = float(m.group(1).replace(',',''))
                                except Exception:
                                    pass
                        image = p.get('image') or p.get('thumbnail') or p.get('image_url')
                        rating = p.get('rating') or p.get('stars')
                        review_count = p.get('review_count') or p.get('reviews') or p.get('ratings')
                        discount_percent = None
                        for dk in ('discount_percent','discountPercentage','discount_pct'):
                            if p.get(dk) is not None:
                                try:
                                    discount_percent = float(str(p.get(dk)).replace('%',''))
                                except Exception:
                                    pass
                                break
                        vendor = p.get('seller') or p.get('vendor') or p.get('source') or 'Online'
                        if name and link and price_val is not None:
                            offers.append({
                                'vendor': vendor,
                                'platform': vendor,
                                'name': name,
                                'price': price_val,
                                'link': link,
                                'image': image,
                                'rating': rating,
                                'review_count': review_count,
                                'discount': None,
                                'discount_percent': discount_percent,
                            })
                    except Exception:
                        continue
                if offers:
                    break
            except Exception:
                continue
        return offers
    except Exception:
        return []

# Provider precedence: RapidAPI -> SerpAPI -> Internal Scrapers
EXTERNAL_PROVIDERS = [provider_rapidapi_generic, provider_serpapi_google_shopping]

# ------------------ Internal scraper mapping ------------------
SCRAPER_MAP = {
    'amazon': scrape_amazon,
    'flipkart': scrape_flipkart,
    'meesho': scrape_meesho,
    'jiomart': scrape_jiomart,
    # extra Indian retailers
    'croma': scrape_croma,
    'reliancedigital': scrape_reliance,
    'tatacliq': scrape_tatacliq,
}

def _scrape_platforms(query: str, platforms: Optional[Sequence[str]]) -> List[Dict]:
    """Run internal scrapers concurrently with a small thread pool."""
    funcs = []
    if platforms:
        normalized = [p.lower() for p in platforms]
        for n in normalized:
            if n in SCRAPER_MAP:
                funcs.append(SCRAPER_MAP[n])
    else:
        funcs = list(SCRAPER_MAP.values())
    if not funcs:
        return []
    results: List[List[Dict]] = []
    max_w = min(len(funcs), _max_workers())
    with ThreadPoolExecutor(max_workers=max_w) as ex:
        futs = [ex.submit(fn, query) for fn in funcs]
        for fut in as_completed(futs):
            try:
                results.append(fut.result() or [])
            except Exception:
                results.append([])
    offers = [o for sub in results for o in sub if o]
    # Dedup similar to existing logic
    deduped: List[Dict] = []
    link_index: Dict[str, int] = {}
    for raw_offer in offers:
        link = raw_offer.get('link') or ''
        if not link:
            deduped.append(raw_offer)
            continue
        if link in link_index:
            existing = deduped[link_index[link]]
            # Prefer lower price if available
            new_price = _normalize_number(raw_offer.get('price'))
            existing_price = _normalize_number(existing.get('price'))
            if new_price is not None and (existing_price is None or new_price < existing_price):
                deduped[link_index[link]] = raw_offer
            else:
                # Merge missing fields
                for k in ('discount', 'discount_percent', 'delivery_days', 'purchase_count', 'image', 'rating', 'review_count'):
                    if existing.get(k) in (None, '', 0) and raw_offer.get(k) not in (None, '', 0):
                        existing[k] = raw_offer.get(k)
        else:
            link_index[link] = len(deduped)
            deduped.append(raw_offer)
    return deduped

def _fetch_external_all(query: str) -> List[Dict]:
    """Run all external providers concurrently and aggregate.
    Providers themselves honor per-call timeouts; we apply a soft outer window too.
    """
    # Disable external providers by default to avoid cross-region noise; enable with ECOM_USE_EXTERNAL=1
    if os.environ.get('ECOM_USE_EXTERNAL', '0') != '1':
        return []
    if not EXTERNAL_PROVIDERS:
        return []
    results: List[List[Dict]] = []
    max_w = min(len(EXTERNAL_PROVIDERS), max(1, _max_workers()))
    timeout_window = max(_provider_timeout() * 1.2, 2.0)
    with ThreadPoolExecutor(max_workers=max_w) as ex:
        futs = [ex.submit(p, query) for p in EXTERNAL_PROVIDERS]
        try:
            for fut in as_completed(futs, timeout=timeout_window):
                try:
                    results.append(fut.result() or [])
                except Exception:
                    results.append([])
        except Exception:
            # timeout overall; collect any finished
            for fut in futs:
                if fut.done():
                    try:
                        results.append(fut.result() or [])
                    except Exception:
                        results.append([])
    offers = [o for sub in results for o in sub if o]
    return offers

def _dedupe_by_link_prefer_lower_price(offers: List[Dict]) -> List[Dict]:
    deduped: List[Dict] = []
    link_index: Dict[str, int] = {}
    for raw_offer in offers:
        link = raw_offer.get('link') or ''
        if not link:
            deduped.append(raw_offer)
            continue
        if link in link_index:
            existing = deduped[link_index[link]]
            new_price = _normalize_number(raw_offer.get('price'))
            existing_price = _normalize_number(existing.get('price'))
            if new_price is not None and (existing_price is None or new_price < existing_price):
                deduped[link_index[link]] = raw_offer
            else:
                for k in ('discount', 'discount_percent', 'delivery_days', 'purchase_count', 'image', 'rating', 'review_count'):
                    if existing.get(k) in (None, '', 0) and raw_offer.get(k) not in (None, '', 0):
                        existing[k] = raw_offer.get(k)
        else:
            link_index[link] = len(deduped)
            deduped.append(raw_offer)
    return deduped

def fast_aggregate_search(query: str, platforms: Optional[Sequence[str]] = None) -> List[Dict]:
    """High-performance product search combining external APIs + internal scrapers.
    Now with concurrent provider/scraper execution and LRU+TTL caching.
    Applies time budget; returns best-effort combined results.
    """
    qkey = query.strip().lower()
    plats_key = tuple(sorted([p.lower() for p in platforms])) if platforms else ('all',)

    # Cache check
    cached = _CACHE.get((qkey, plats_key))
    if cached is not None:
        return cached

    # Run external and internal in parallel within a soft total time budget
    total_deadline = time.time() + _total_budget_sec()
    results_external: List[Dict] = []
    results_internal: List[Dict] = []

    with ThreadPoolExecutor(max_workers=min(2, _max_workers())) as ex:
        fut_ext = ex.submit(_fetch_external_all, qkey)
        fut_int = ex.submit(_scrape_platforms, qkey, platforms)
        futs = [fut_ext, fut_int]
        try:
            for fut in as_completed(futs, timeout=max(1.0, _total_budget_sec())):
                try:
                    if fut is fut_ext:
                        results_external = fut.result() or []
                    elif fut is fut_int:
                        results_internal = fut.result() or []
                except Exception:
                    continue
                # Optional early exit if both arrived or time exceeded
                if (results_external or fut_ext.done()) and (results_internal or fut_int.done()):
                    break
                if time.time() >= total_deadline:
                    break
        except Exception:
            # Timeout: collect any finished
            for fut in futs:
                if fut.done():
                    try:
                        res = fut.result() or []
                        if fut is fut_ext:
                            results_external = res
                        else:
                            results_internal = res
                    except Exception:
                        pass

    combined = results_external + results_internal

    # Enforce platform allowlist and correct platform normalization + domain check
    # Normalize platform names where possible; do NOT drop unknown platforms to keep breadth and speed
    normalized_combined: List[Dict] = []
    for o in combined:
        try:
            plat_norm = _normalize_platform_name(o.get('platform') or o.get('vendor'), o.get('link'))
            if plat_norm:
                cap_map = {
                    'amazon': 'Amazon',
                    'flipkart': 'Flipkart',
                    'jiomart': 'JioMart',
                    'meesho': 'Meesho',
                    'croma': 'Croma',
                    'reliancedigital': 'Reliance Digital',
                    'tatacliq': 'TataCliq',
                    'myntra': 'Myntra',
                    'ajio': 'AJIO',
                }
                o['platform'] = cap_map.get(plat_norm, plat_norm.capitalize())
                o['vendor'] = o.get('vendor') or o['platform']
            normalized_combined.append(o)
        except Exception:
            normalized_combined.append(o)
    combined = normalized_combined
    if not combined:
        # fallback legacy aggregator last resort
        try:
            combined = search_all_platforms(query, platforms=platforms)
        except Exception:
            combined = []

    # Basic normalization: ensure price numeric where possible
    for o in combined:
        if isinstance(o.get('price'), str):
            try:
                import re
                m = re.search(r'([\d,]+(?:\.\d+)?)', o['price'])
                if m:
                    o['price'] = float(m.group(1).replace(',', ''))
            except Exception:
                pass

    # Currency normalization heuristic simplified: keep all numeric prices; skip only non-numeric entries
    cleaned: List[Dict] = []
    for o in combined:
        p = o.get('price')
        try:
            _ = float(p)
            cleaned.append(o)
        except Exception:
            continue
    combined = cleaned

    # Deduplicate by link across external+internal, prefer lower price
    combined = _dedupe_by_link_prefer_lower_price(combined)

    # Sort by price ascending for primary relevance quick display
    def _pval(x):
        return _normalize_number(x.get('price')) or 1e12
    combined.sort(key=_pval)

    # Cache non-empty
    if combined:
        _CACHE.set((qkey, plats_key), combined)
    return combined

__all__ = [
    'fast_aggregate_search',
    'provider_serpapi_google_shopping',
]
