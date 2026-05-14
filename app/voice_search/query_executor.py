"""Perform SERP API product search (Google Shopping) in isolation.

This mirrors the alpha search behavior:
 - Try a dedicated secondary key first; fallback to primary key/env
 - Bias to India (gl=in, google.co.in, location=India)
 - Filter to allowed Indian e-commerce domains and INR currency

Network errors or missing API key result in empty list—never raise outward.
"""
from __future__ import annotations
from typing import Any, List, Dict, Tuple
import requests
import time
from .config import get_serp_primary_key, get_serp_secondary_key, serp_strict_only

SERP_ENDPOINT = "https://serpapi.com/search.json"

ALLOWED_DOMAINS = (
    'amazon.in', 'flipkart.com', 'jiomart.com', 'meesho.com', 'croma.com', 'reliancedigital.in', 'tatacliq.com',
    'ajio.com', 'nykaa.com', 'snapdeal.com'
)

# Map SERP 'source' labels to expected merchant domains (for google.* links)
SOURCE_TO_DOMAIN = {
    'amazon': 'amazon.in',
    'amazon.in': 'amazon.in',
    'flipkart': 'flipkart.com',
    'jiomart': 'jiomart.com',
    'meesho': 'meesho.com',
    'croma': 'croma.com',
    'reliance digital': 'reliancedigital.in',
    'reliancedigital': 'reliancedigital.in',
    'tatacliq': 'tatacliq.com',
    'ajio': 'ajio.com',
    'nykaa': 'nykaa.com',
    'snapdeal': 'snapdeal.com',
}


def _parse_price(raw: str | None) -> float | None:
    if not raw:
        return None
    # Remove currency symbols and commas
    cleaned = raw.replace("$", "").replace("₹", "").replace(",", "").strip()
    # Handle ranges like "12.99 to 15.99"
    if " to " in cleaned:
        cleaned = cleaned.split(" to ")[0]
    try:
        return float(cleaned)
    except Exception:
        return None


def _domain(url: str) -> str | None:
    try:
        from urllib.parse import urlparse
        h = urlparse(url).hostname or ''
        return h.replace('www.', '')
    except Exception:
        return None


def _normalize(shopping_results: List[Dict[str, Any]], *, debug: bool = False) -> List[Dict[str, Any]]:
    offers: List[Dict[str, Any]] = []
    for p in shopping_results:
        # Prefer a direct product_link to merchant if available
        link = p.get('product_link') or p.get('link') or ''
        if not link:
            continue
        dom = _domain(link) or ''
        allowed = bool(dom) and any(dom.endswith(d) for d in ALLOWED_DOMAINS)
        # If link is to Google but the source is a known merchant, allow based on source
        if not allowed and dom.startswith('google.'):
            src_label = (p.get('source') or p.get('source_name') or '').strip().lower()
            mapped = SOURCE_TO_DOMAIN.get(src_label)
            if mapped and any(mapped.endswith(d) for d in ALLOWED_DOMAINS):
                allowed = True
                # Keep link as-is (Google shopping deep link), but set platform from source
        if not allowed and not debug:
            # Skip strict when not debugging
            continue
        price_val = None
        if isinstance(p.get('extracted_price'), (int, float)):
            price_val = float(p.get('extracted_price'))
        if price_val is None:
            price_val = _parse_price(p.get('price'))
        # Currency: prefer INR
        currency = p.get('currency')
        price_raw = p.get('price') or ''
        if not currency:
            if isinstance(price_raw, str) and ('₹' in price_raw or 'INR' in price_raw.upper() or dom.endswith('.in')):
                currency = 'INR'
        currency_mismatch = bool(currency and currency != 'INR')
        original_price = p.get('extracted_old_price')
        if original_price is None and isinstance(p.get('old_price'), str):
            original_price = _parse_price(p.get('old_price'))
        discount_percent = None
        if isinstance(original_price, (int, float)) and isinstance(price_val, (int, float)) and original_price > 0 and price_val <= original_price:
            try:
                discount_percent = round((original_price - price_val) / original_price * 100)
            except Exception:
                discount_percent = None
        platform = p.get("source") or dom
        item = {
            "title": p.get("title") or p.get("product_title"),
            "name": p.get("title") or p.get("product_title"),
            "link": link,
            "image": p.get("thumbnail") or p.get("image"),
            "platform": platform,
            "price": price_val,
            "original_price": original_price,
            "discount_percent": discount_percent,
            "currency": currency or "INR",
            "rating": p.get("rating"),
            "review_count": p.get("reviews"),
        }
        if debug:
            m = item.setdefault("_meta", {})
            m["unallowed_domain"] = not allowed
            m["currency_mismatch"] = currency_mismatch
        if (not currency_mismatch) or debug:
            offers.append(item)
    return offers


def execute_search(query: str, intent: str, filters: Dict[str, Any], *, debug: bool = False) -> List[Dict[str, Any]]:
    """Return normalized offers with rich meta and guaranteed fallback.

    Meta fields added per offer under _meta:
      - intent
      - took_ms (SERP round trip duration)
      - source: 'serp' | 'aggregator' | 'synthetic'
      - serp_key_used (only for SERP source)
      - fallback_used (present if aggregator or synthetic path taken)
    """
    if not query:
        return []
    # Prefer primary key first, then optional secondary
    keys = [get_serp_primary_key(), get_serp_secondary_key()]
    serp_key_used: str | None = None
    all_offers: List[Dict[str, Any]] = []
    start = time.perf_counter()
    for key in keys:
        if not key:
            continue
        params = {
            'engine': 'google_shopping', 'q': query, 'api_key': key,
            'gl': 'in', 'hl': 'en', 'google_domain': 'google.co.in', 'location': 'India', 'num': 50,
        }
        try:
            resp = requests.get(SERP_ENDPOINT, params=params, timeout=8.0, headers={'User-Agent': 'Mozilla/5.0 (EconoMind Voice bot)'});
            if resp.status_code != 200:
                continue
            data = resp.json()
        except Exception:
            continue
        raw_results = data.get('shopping_results') or []
        offers = _normalize(raw_results, debug=debug)
        if offers:
            all_offers = offers
            serp_key_used = key
            break
    # If primary engine yielded nothing, try alternate Google engine with tbm=shop
    if not all_offers and any(keys):
        for key in keys:
            if not key:
                continue
            params = {
                'engine': 'google', 'q': query, 'api_key': key,
                'gl': 'in', 'hl': 'en', 'google_domain': 'google.co.in', 'location': 'India', 'num': 50,
                'tbm': 'shop',
            }
            try:
                resp = requests.get(SERP_ENDPOINT, params=params, timeout=8.0, headers={'User-Agent': 'Mozilla/5.0 (EconoMind Voice bot)'} )
                if resp.status_code != 200:
                    continue
                data = resp.json()
            except Exception:
                continue
            raw_results = data.get('shopping_results') or []
            offers = _normalize(raw_results, debug=debug)
            if offers:
                all_offers = offers
                serp_key_used = key
                break
    took = (time.perf_counter() - start) * 1000
    offers = all_offers
    fallback_used: str | None = None
    # Respect strict SERP-only mode (no fallbacks) if enabled
    if not serp_strict_only():
        # Aggregator fallback if SERP empty
        if not offers:
            try:
                from app.services.product_providers import fast_aggregate_search  # type: ignore
                agg = fast_aggregate_search(query, platforms=None) or []
                norm: List[Dict[str, Any]] = []
                for a in agg:
                    norm.append({
                        "title": a.get("title") or a.get("name"),
                        "name": a.get("name") or a.get("title"),
                        "link": a.get("link") or a.get("url"),
                        "image": a.get("image"),
                        "platform": a.get("platform") or a.get("vendor"),
                        "price": a.get("price"),
                        "original_price": a.get("original_price"),
                        "discount_percent": a.get("discount_percent"),
                        "currency": "INR",
                        "rating": a.get("rating"),
                        "review_count": a.get("review_count"),
                    })
                if norm:
                    offers = norm
                    fallback_used = "aggregator"
            except Exception:
                pass
        # Synthetic sample fallback if still empty to guarantee UX
        if not offers:
            base = " ".join(query.split()[:3]).strip() or query.strip()
            synthetic: List[Dict[str, Any]] = []
            for idx, price in enumerate([299, 499, 699], start=1):
                synthetic.append({
                    "title": f"{base.title()} Option {idx}",
                    "name": f"{base.title()} Option {idx}",
                    "link": f"https://example.com/{base.replace(' ', '-')}/{idx}",
                    "image": None,
                    "platform": "demo",
                    "price": float(price),
                    "original_price": None,
                    "discount_percent": None,
                    "currency": "INR",
                    "rating": None,
                    "review_count": None,
                })
            offers = synthetic
            fallback_used = "synthetic"
    # Sort if requested
    sort_mode = filters.get("sort")
    if sort_mode == "price_asc":
        offers = sorted(offers, key=lambda o: (o["price"] is None, o["price"]))
    # Attach meta
    for o in offers:
        m = o.setdefault("_meta", {})
        m["intent"] = intent
        m["took_ms"] = took
        if serp_key_used:
            m["serp_key_used"] = bool(serp_key_used)
        if fallback_used:
            m["fallback_used"] = fallback_used
        if serp_key_used:
            m["source"] = "serp"
        elif fallback_used == "aggregator":
            m["source"] = "aggregator"
        else:
            m["source"] = "synthetic"
    return offers

