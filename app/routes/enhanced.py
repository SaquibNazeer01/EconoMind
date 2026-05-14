


from fastapi import APIRouter, Depends, HTTPException, Query
import json
from typing import Dict, List
import asyncio
from sqlalchemy.orm import Session
from app import models
from app.models import Product
from app.database import get_db
from ..services.notification_service import notification_service
from ..services.interest_detector import interest_detector
from ..data_integration.offer_tracker import offer_tracker
from ..services.history_miner import scan_chrome_history, list_chrome_profiles, count_history_urls
from app.services.my_platform_scraper import (
    fetch_amazon_orders,
    search_all_platforms,
    cached_search_all_platforms,
    find_cheaper_offers,
    scrape_amazon,
    scrape_flipkart,
    scrape_meesho,
    scrape_jiomart,
    scrape_croma,
    scrape_reliance,
    scrape_tatacliq,
    score_and_rank_offers,
    filter_offers,
    explain_best_offer,
)
from app.services.product_providers import fast_aggregate_search
import os
import time
import urllib.request
import urllib.parse
import ssl
import requests
import config as app_config

router = APIRouter(prefix="/enhanced", tags=["Enhanced Features"])

# Add product search endpoint for dashboard product search tab
@router.get("/search-product")
def search_product(
    product_name: str,
    budget: float = Query(100000, ge=0, description="Legacy max price ceiling (₹). Use max_price instead for new filters."),
    max_results: int = Query(10, ge=1, le=50),
    platform: str = Query("all", description="Platform to search: all|amazon|flipkart|meesho|jiomart|croma|reliance|tatacliq"),
    platforms: List[str] | None = Query(None, description="Optional list of platforms to include"),
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    min_discount_percent: float | None = Query(None, ge=0, le=100),
    max_delivery_days: int | None = Query(None, ge=0, le=30),
    min_purchase_count: int | None = Query(None, ge=0),
    min_rating: float | None = Query(None, ge=0, le=5),
    min_review_count: int | None = Query(None, ge=0),
    require_best_seller: int | None = Query(None, description="1 to require best seller/choice tag"),
    require_image: int | None = Query(None, description="1 to require image present"),
    user_id: int | None = Query(None, description="Optional user id to record a search event"),
    debug: int | None = Query(None, description="Set to 1 to return diagnostics about filtering decisions."),
    auto_relax: int | None = Query(1, description="If 1 (default) automatically relax filters when no offers match."),
):
    """
    Search for cheapest offers for a product name.

    - platform=all (default) searches across platforms and aggregates.
    - platform=<vendor> limits search to a single platform (one at a time).
    """
    try:
        platform = (platform or "all").strip().lower()

        # Map platform key to specific scraper
        scraper_map = {
            "amazon": scrape_amazon,
            "flipkart": scrape_flipkart,
            "meesho": scrape_meesho,
            "jiomart": scrape_jiomart,
            # additional Indian retailers
            "croma": scrape_croma,
            "reliance": scrape_reliance,          # alias
            "reliancedigital": scrape_reliance,
            "tatacliq": scrape_tatacliq,
            "tata": scrape_tatacliq,              # alias
        }

        # Normalize potentially ambiguous platform names to internal keys used by aggregator
        def _normalize_platform_key(p: str) -> str:
            p = (p or "").strip().lower()
            if p in ("reliance", "reliance digital", "reliance-digital"):
                return "reliancedigital"
            if p in ("tata", "tata cliq", "tata-cliq"):
                return "tatacliq"
            return p

        selected_platforms: List[str] | None = None
        platform_normalized = (platform or "all").strip().lower()
        if platform_normalized != "all":
            platform_normalized = _normalize_platform_key(platform_normalized)
            scraper = scraper_map.get(platform_normalized)
            if not scraper:
                raise HTTPException(status_code=400, detail=f"Unsupported platform: {platform}")
            selected_platforms = [platform_normalized]
        elif platforms:
            selected_platforms = [_normalize_platform_key(p) for p in platforms if isinstance(p, str)]

        # Use aggregator + legacy multi-scraper without Selenium toggling for maximum coverage
        offers = fast_aggregate_search(product_name, platforms=selected_platforms)
        if not offers:
            offers = cached_search_all_platforms(product_name, platforms=selected_platforms)
        if not offers and selected_platforms:
            offers = fast_aggregate_search(product_name, platforms=None)

        effective_max_price = max_price if max_price is not None else budget
        # Platform filters: expand common aliases/spaces for reliable matching
        def _expand_platform_filters(items: List[str]) -> set[str]:
            out = set()
            alias_map = {
                "amazon": {"amazon"},
                "flipkart": {"flipkart"},
                "meesho": {"meesho"},
                "jiomart": {"jiomart"},
                "croma": {"croma"},
                "reliancedigital": {"reliancedigital", "reliance digital"},
                "tatacliq": {"tatacliq", "tata cliq"},
            }
            for it in items:
                key = _normalize_platform_key(it)
                if key in alias_map:
                    out.update(alias_map[key])
                else:
                    out.add(key)
            return out

        platform_filters = _expand_platform_filters(selected_platforms) if selected_platforms else (
            _expand_platform_filters(platforms) if platforms else None
        )
        applied_filters = {
            "min_price": min_price,
            "max_price": effective_max_price if max_price is not None else None,
            "min_discount_percent": min_discount_percent,
            "max_delivery_days": max_delivery_days,
            "min_purchase_count": min_purchase_count,
            "min_rating": min_rating,
            "min_review_count": min_review_count,
            "require_best_seller": bool(require_best_seller) if require_best_seller is not None else None,
            "require_image": bool(require_image) if require_image is not None else None,
            "platforms": sorted(list(platform_filters)) if platform_filters else None,
        }

        # Diagnostics: capture filtering decisions if debug requested
        filtered = []
        diagnostics = []
        if offers:
            if debug == 1:
                # We'll inspect a limited number of offers for exclusion reasons
                for off in offers[:50]:
                    prepared = {
                        **off
                    }
                    # Re-use the same normalization used in filter_offers via private helpers
                    try:
                        from app.services.my_platform_scraper import _prepare_offer_fields, _offer_matches_filters
                        ready = _prepare_offer_fields(prepared)
                        matches = _offer_matches_filters(
                            ready,
                            min_price,
                            effective_max_price,
                            min_discount_percent,
                            max_delivery_days,
                            min_purchase_count,
                            platform_filters,
                            min_rating,
                            min_review_count,
                            bool(require_best_seller) if require_best_seller is not None else None,
                            bool(require_image) if require_image is not None else None,
                        )
                        if matches:
                            cleaned = dict(ready)
                            cleaned.pop('price_value', None)
                            filtered.append(cleaned)
                        else:
                            # Determine reasons
                            reasons = []
                            pv = ready.get('price_value')
                            if min_price is not None and (pv is None or pv < min_price):
                                reasons.append(f'price<{min_price}')
                            if effective_max_price is not None and (pv is None or pv > effective_max_price):
                                reasons.append(f'price>{effective_max_price}')
                            dp = ready.get('discount_percent')
                            if min_discount_percent is not None and (dp is None or dp < min_discount_percent):
                                reasons.append(f'discount<{min_discount_percent}')
                            dd = ready.get('delivery_days')
                            if max_delivery_days is not None and (dd is None or dd > max_delivery_days):
                                reasons.append(f'delivery>{max_delivery_days}')
                            pc = ready.get('purchase_count')
                            if min_purchase_count is not None and (pc is None or pc < min_purchase_count):
                                reasons.append(f'purchase<{min_purchase_count}')
                            rr = ready.get('review_count')
                            if min_review_count is not None and (rr is None or rr < min_review_count):
                                reasons.append(f'reviews<{min_review_count}')
                            rt = ready.get('rating')
                            if min_rating is not None and (rt is None or rt < min_rating):
                                reasons.append(f'rating<{min_rating}')
                            if require_best_seller and not bool(ready.get('best_seller')):
                                reasons.append('no best_seller')
                            if require_image and not (ready.get('image') or '').strip():
                                reasons.append('no image')
                            plat = (ready.get('platform') or '').lower()
                            if platform_filters and plat not in platform_filters:
                                reasons.append(f'platform not in {sorted(platform_filters)}')
                            diagnostics.append({
                                'offer_preview': {
                                    'name': ready.get('name') or ready.get('title'),
                                    'platform': ready.get('platform'),
                                    'price': ready.get('price'),
                                    'discount_percent': ready.get('discount_percent'),
                                    'delivery_days': ready.get('delivery_days'),
                                    'purchase_count': ready.get('purchase_count'),
                                },
                                'excluded': True,
                                'reasons': reasons or ['no-match']
                            })
                    except Exception:
                        # fallback – if helpers unavailable just apply original filter_offers
                        filtered = filter_offers(
                            offers,
                            min_price,
                            effective_max_price,
                            min_discount_percent,
                            max_delivery_days,
                            min_purchase_count,
                            platform_filters,
                        )
                        break
            else:
                filtered = filter_offers(
                    offers,
                    min_price,
                    effective_max_price,
                    min_discount_percent,
                    max_delivery_days,
                    min_purchase_count,
                    platform_filters,
                    min_rating=min_rating,
                    min_review_count=min_review_count,
                    require_best_seller=bool(require_best_seller) if require_best_seller is not None else None,
                    require_image=bool(require_image) if require_image is not None else None,
                )

        def price_val(o):
            try:
                return float(str(o.get("price", "")).replace("₹", "").replace(",", "").strip())
            except Exception:
                return float("inf")

        filtered = sorted(filtered, key=price_val)
        filtered = filtered[: max(1, int(max_results))]

        # Produce a best recommendation with XAI explanation using the composite score
        best = None
        best_explanation = None
        try:
            if filtered:
                ranked = score_and_rank_offers(filtered)
                if ranked:
                    best = ranked[0]
                    # remove internal contrib if present for response brevity
                    if isinstance(best, dict) and best.get('_contrib') is not None:
                        bcopy = dict(best)
                        bcopy.pop('_contrib', None)
                        best = bcopy
                    best_explanation = explain_best_offer(filtered, ranked[0])
        except Exception:
            best = filtered[0] if filtered else None
            best_explanation = None

        if not filtered:
            # Optional auto-relaxation sequence if enabled
            relaxed_offers = []
            relaxed_steps = []
            if auto_relax == 1 and offers:
                # 1) Drop discount / delivery / purchase constraints
                relaxed_steps.append("drop_secondary_filters")
                for off in offers:
                    try:
                        from app.services.my_platform_scraper import _prepare_offer_fields, _offer_matches_filters
                        ready = _prepare_offer_fields(off)
                        if _offer_matches_filters(
                            ready,
                            min_price,
                            effective_max_price,
                            None,  # drop discount
                            None,  # drop delivery
                            None,  # drop purchase count
                            platform_filters,
                            min_rating,
                            min_review_count,
                            bool(require_best_seller) if require_best_seller is not None else None,
                            bool(require_image) if require_image is not None else None,
                        ):
                            c = dict(ready)
                            c.pop('price_value', None)
                            relaxed_offers.append(c)
                    except Exception:
                        break
                # 2) If still empty, broaden platforms once (only if user restricted)
                if not relaxed_offers and platform_filters:
                    relaxed_steps.append("broaden_platforms")
                    for off in offers:
                        try:
                            from app.services.my_platform_scraper import _prepare_offer_fields, _offer_matches_filters
                            ready = _prepare_offer_fields(off)
                            if _offer_matches_filters(
                                ready,
                                min_price,
                                effective_max_price,
                                None,
                                None,
                                None,
                                None,  # no platform restriction
                                min_rating,
                                min_review_count,
                                bool(require_best_seller) if require_best_seller is not None else None,
                                bool(require_image) if require_image is not None else None,
                            ):
                                c = dict(ready)
                                c.pop('price_value', None)
                                relaxed_offers.append(c)
                        except Exception:
                            break
                # 3) If still empty, ignore min/max price (except negative) and just return cheapest raw offers
                if not relaxed_offers:
                    relaxed_steps.append("return_unfiltered_sample")
                    def _p(o):
                        try:
                            return float(str(o.get('price')).replace('₹','').replace(',','').strip())
                        except Exception:
                            return 1e12
                    relaxed_offers = sorted(offers, key=_p)[: max(5, max_results)]
            response = {
                "cheapest_offers": [],
                "error": "No offers matched the selected filters.",
                "total_offers": len(offers),
                "filtered_count": 0,
                "applied_filters": {k: v for k, v in applied_filters.items() if v is not None},
            }
            if debug == 1:
                response["diagnostics"] = diagnostics[:25]
            if auto_relax == 1 and relaxed_offers:
                response["relaxed_offers"] = relaxed_offers[:max_results]
                response["relaxation_steps"] = relaxed_steps
                if not filtered and relaxed_offers:
                    response["note"] = "Returned relaxed_offers after auto relaxation sequence."
            if debug == 1:
                response.setdefault("suggestions", [
                    "Try removing min_price/max_price or widening budget.",
                    "Remove min_discount_percent if set.",
                    "Avoid strict delivery or purchase count filters.",
                    "Ensure platform name is correct or use platform=all.",
                ])
            return response

        resp = {
            "cheapest_offers": filtered,
            "total_offers": len(offers),
            "filtered_count": len(filtered),
            "applied_filters": {k: v for k, v in applied_filters.items() if v is not None},
        }
        if best:
            resp["best_offer"] = best
        if best_explanation:
            resp["best_explanation"] = best_explanation
        if debug == 1:
            resp["diagnostics"] = diagnostics[:25]
        # Record a lightweight product_search event if user_id provided
        if user_id is not None:
            try:
                from app.models import UserEvent
                from app.database import SessionLocal
                db = SessionLocal()
                ev = UserEvent(
                    user_id=int(user_id),
                    event_type="product_search",
                    source="in-app",
                    query=product_name,
                    payload=json.dumps({"platforms": selected_platforms or platforms, "filters": applied_filters}),
                )
                db.add(ev)
                db.commit()
                db.close()
            except Exception:
                pass
        return resp
    except HTTPException:
        # re-raise FastAPI HTTP exceptions
        raise
    except Exception as e:
        import traceback
        print("Product search error:", traceback.format_exc())
        return {"cheapest_offers": [], "error": f"Product search failed: {e}"}


# Add detect offers endpoint below router definition
@router.get("/detect-offers")
def detect_offers(
    product_name: str,
    product_link: str | None = None,
    user_id: int | None = Query(None),
    current_price: float | None = Query(None, description="Current known price (₹) to compare against")
):
    """
    Detect cheaper offers for a given product using SerpAPI Google Shopping (when enabled).

    - Uses `product_name` as the primary query, optionally enriched by tokens from `product_link`.
    - Compares candidate offer prices with `current_price` if provided; otherwise attempts to
      look up a baseline price from the local DB (Product/ECommerceOrder).
    - Falls back to legacy scraper-based detection if SerpAPI is not configured or returns nothing.
    - Returns { "cheaper_offers": [ { vendor/platform, price, link, image? } ... ] }.
    """
    import os
    from app.services.product_providers import provider_serpapi_google_shopping
    from app.services.my_platform_scraper import find_cheaper_offers as legacy_detect

    # Ensure SerpAPI key is visible via env for provider implementation
    serp_key = os.environ.get("SERPAPI_KEY") or getattr(app_config.config, "SERP_API_KEY", None)
    if serp_key and os.environ.get("SERPAPI_KEY") != serp_key:
        try:
            os.environ["SERPAPI_KEY"] = str(serp_key)
        except Exception:
            pass
    # Explicitly enable SerpAPI provider if key exists
    if serp_key:
        os.environ["PRODUCT_API_ENABLE_SERPAPI"] = "1"

    # 1) Determine baseline (current) price
    baseline_price: float | None = None
    try:
        if current_price is not None:
            baseline_price = float(current_price)
    except Exception:
        baseline_price = None
    if baseline_price is None:
        try:
            from app.database import SessionLocal
            from app import models
            db = SessionLocal()
            # Prefer product_link exact match
            prod = None
            if product_link:
                prod = db.query(models.Product).filter(models.Product.product_link == product_link).first()
            if not prod:
                # Fall back to name (best-effort)
                prod = db.query(models.Product).filter(models.Product.name == product_name).order_by(models.Product.updated_at.desc()).first()
            if prod and prod.price:
                try:
                    baseline_price = float(prod.price)
                except Exception:
                    baseline_price = None
            if baseline_price is None and prod and prod.order_id:
                # Try find corresponding order amount
                ord_obj = db.query(models.ECommerceOrder).filter(models.ECommerceOrder.order_id == prod.order_id).first()
                if ord_obj and ord_obj.total_amount:
                    try:
                        baseline_price = float(ord_obj.total_amount)
                    except Exception:
                        pass
            db.close()
        except Exception:
            baseline_price = baseline_price  # keep as is

    # 2) Build a refined query
    raw_name = (product_name or "").strip()
    def _refine_product_query(name: str, link: str | None = None) -> str:
        try:
            import re as _re
            # Drop bracket/paren content which often includes size/color/pack
            s = _re.sub(r"\([^\)]*\)", " ", name)
            s = _re.sub(r"\[[^\]]*\]", " ", s)
            # Normalize separators
            s = _re.sub(r"[\-_/|]+", " ", s)
            # Common noise words to remove
            noise = {
                'comfort','slim','fit','pure','checked','casual','regular','men','man','women','woman','boys','girls',
                'pack','packof','packof3','packof2','packof4','packof5','combo','size','ml','gm','g','kg','l','ltr','meter','inch','inches',
                'for','with','and','&','avatar','spray','pcs','piece','pieces','unisex','color','colour','alpha'
            }
            tokens = [t for t in _re.split(r"\s+", s) if t]
            # Category lexicon (lowercase)
            cat_map = {
                't-shirt':'tshirt','tshirt':'tshirt','tee':'tshirt',
                'shirt':'shirt','jeans':'jeans','shorts':'shorts','trouser':'trouser','pant':'pant','sneakers':'shoes','shoes':'shoes',
                'deodorant':'deodorant','deo':'deodorant','perfume':'perfume','fragrance':'perfume','spray':'deodorant',
                'phone':'phone','mobile':'phone','smartphone':'phone',
                'laptop':'laptop','earbuds':'earbuds','earbud':'earbuds','headphones':'headphones','headset':'headphones',
                'watch':'watch','smartwatch':'watch', 'shirt.':'shirt'
            }
            # Find category index
            cat_idx = None
            cat_norm = None
            for i, t in enumerate(tokens):
                tl = t.lower().strip(',.')
                if tl in cat_map:
                    cat_idx = i
                    cat_norm = cat_map[tl]
                    break
            # Brand: take leading capitalized words (not in noise) before category
            brand_parts: list[str] = []
            stop_at = cat_idx if cat_idx is not None else len(tokens)
            for t in tokens[:stop_at]:
                plain = t.strip(',.')
                if plain.lower() in noise:
                    continue
                # Keep words starting with uppercase (heuristic for brand)
                if plain[:1].isupper():
                    brand_parts.append(plain)
                else:
                    # stop when lowercase encountered early
                    if brand_parts:
                        break
            brand = " ".join(brand_parts[:3]).strip()
            # If brand empty, take first 1-2 non-noise tokens
            if not brand:
                core = [t for t in tokens if t.lower() not in noise]
                brand = " ".join(core[:2]).strip()
            # Compose query
            if cat_norm:
                q = f"{brand} {cat_norm}".strip()
            else:
                q = brand or name
            # Append ASIN from Amazon dp link if present to tighten match
            if link and "/dp/" in link:
                m = _re.search(r"/dp/([A-Z0-9]{10})", link)
                if m:
                    q = f"{q} {m.group(1)}"
            # Light cleanup
            q = _re.sub(r"\s+", " ", q).strip()
            return q or name
        except Exception:
            return name

    query_refined = _refine_product_query(raw_name, product_link)
    query = query_refined

    cheaper_offers: list[dict] = []
    used_serp = False

    # 3) Try SerpAPI provider first (if configured)
    try:
        if serp_key:
            raw_offers = provider_serpapi_google_shopping(query) or []
            # Normalize/guard shape and filter to India-friendly domains when link available
            norm_offers: list[dict] = []
            for o in raw_offers:
                link = o.get("link") or ""
                dom = _domain(link) if link else None
                if link and dom and any(dom.endswith(ad) for ad in ALLOWED_DOMAINS):
                    try:
                        price_val = float(o.get("price"))
                    except Exception:
                        # best-effort extract from string
                        price_val = _price_value(o.get("price"))
                    if price_val is None:
                        continue
                    norm_offers.append({
                        "vendor": o.get("platform") or o.get("vendor") or (dom or "Online"),
                        "platform": o.get("platform") or o.get("vendor") or (dom or "Online"),
                        "name": o.get("name"),
                        "price": price_val,
                        "link": link,
                        "image": o.get("image"),
                    })
            # Compare against baseline when available; else take top few cheapest
            if baseline_price is not None:
                cheaper_offers = [o for o in norm_offers if isinstance(o.get("price"), (int, float)) and o["price"] < baseline_price]
            else:
                # No baseline: pick top-3 by price as potential deals
                norm_offers.sort(key=lambda x: x.get("price") or 1e12)
                cheaper_offers = norm_offers[:3]
            used_serp = True
    except Exception:
        cheaper_offers = []
        used_serp = False

    # If refined query yielded nothing, one retry with original full name
    if serp_key and not cheaper_offers and query_refined != raw_name:
        try:
            raw_offers = provider_serpapi_google_shopping(raw_name) or []
            norm_offers = []
            for o in raw_offers:
                link = o.get("link") or ""
                dom = _domain(link) if link else None
                if link and dom and any(dom.endswith(ad) for ad in ALLOWED_DOMAINS):
                    try:
                        price_val = float(o.get("price"))
                    except Exception:
                        price_val = _price_value(o.get("price"))
                    if price_val is None:
                        continue
                    norm_offers.append({
                        "vendor": o.get("platform") or o.get("vendor") or (dom or "Online"),
                        "platform": o.get("platform") or o.get("vendor") or (dom or "Online"),
                        "name": o.get("name"),
                        "price": price_val,
                        "link": link,
                        "image": o.get("image"),
                    })
            if baseline_price is not None:
                cheaper_offers = [o for o in norm_offers if isinstance(o.get("price"), (int, float)) and o["price"] < baseline_price]
            else:
                norm_offers.sort(key=lambda x: x.get("price") or 1e12)
                cheaper_offers = norm_offers[:3]
            used_serp = True
        except Exception:
            pass

    # 4) Fallback to legacy lightweight scrapers if SerpAPI not available or yielded nothing
    if not cheaper_offers:
        try:
            legacy = legacy_detect(product_name, product_link) or []
            # Try to coerce legacy price values and apply baseline comparison if possible
            processed: list[dict] = []
            for o in legacy:
                p = _price_value(o.get("price"))
                if p is None:
                    # already numeric? try float
                    try:
                        p = float(o.get("price"))
                    except Exception:
                        p = None
                if p is None:
                    continue
                out = {
                    "vendor": o.get("vendor") or o.get("platform") or "Online",
                    "platform": o.get("platform") or o.get("vendor") or "Online",
                    "name": o.get("title") or o.get("name") or product_name,
                    "price": p,
                    "link": o.get("link"),
                }
                if baseline_price is None or p < baseline_price:
                    processed.append(out)
            cheaper_offers = processed
        except Exception:
            cheaper_offers = []

    # Record a lightweight event
    if user_id is not None:
        try:
            from app.models import UserEvent
            from app.database import SessionLocal
            db = SessionLocal()
            ev = UserEvent(
                user_id=int(user_id),
                event_type="offer_check",
                source="in-app",
                query=query,
                url=product_link,
                payload=json.dumps({
                    "offers_found": len(cheaper_offers),
                    "baseline_price": baseline_price,
                    "used_serp": bool(used_serp),
                    "refined_query": query_refined,
                }),
            )
            db.add(ev)
            db.commit()
            db.close()
        except Exception:
            pass

    return {"cheaper_offers": cheaper_offers}


@router.get("/compare")
def compare_products(
    product_name: str,
    platform: str = Query("all", description="Platform to search: all|amazon|flipkart|meesho|jiomart|croma|reliance|tatacliq"),
    budget: float = Query(100000, ge=0, description="Legacy max price ceiling (₹). Use max_price instead for new filters."),
    max_results: int = Query(12, ge=1, le=50),
    platforms: List[str] | None = Query(None, description="Optional list of platforms to include"),
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    min_discount_percent: float | None = Query(None, ge=0, le=100),
    max_delivery_days: int | None = Query(None, ge=0, le=30),
    min_purchase_count: int | None = Query(None, ge=0),
    min_rating: float | None = Query(None, ge=0, le=5),
    min_review_count: int | None = Query(None, ge=0),
    require_best_seller: int | None = Query(None),
    require_image: int | None = Query(None),
    user_id: int | None = Query(None, description="Optional user id to record a compare event"),
):
    """
    Search products across platforms (or a single one) and rank results by a composite score
    that considers price (60%), rating (30%), and review volume (10%).
    Returns 'ranked_offers' (desc by score) and the 'best_offer'.
    """
    platform = (platform or "all").strip().lower()
    scraper_map = {
        "amazon": scrape_amazon,
        "flipkart": scrape_flipkart,
        "meesho": scrape_meesho,
        "jiomart": scrape_jiomart,
        # additional Indian retailers
        "croma": scrape_croma,
        "reliance": scrape_reliance,          # alias
        "reliancedigital": scrape_reliance,
        "tatacliq": scrape_tatacliq,
        "tata": scrape_tatacliq,              # alias
    }

    def _normalize_platform_key(p: str) -> str:
        p = (p or "").strip().lower()
        if p in ("reliance", "reliance digital", "reliance-digital"):
            return "reliancedigital"
        if p in ("tata", "tata cliq", "tata-cliq"):
            return "tatacliq"
        return p
    try:
        platform_normalized = (platform or "all").strip().lower()
        selected_platforms: List[str] | None = None
        if platform_normalized != "all":
            platform_normalized = _normalize_platform_key(platform_normalized)
            scraper = scraper_map.get(platform_normalized)
            if not scraper:
                raise HTTPException(status_code=400, detail=f"Unsupported platform: {platform}")
            selected_platforms = [platform_normalized]
        elif platforms:
            selected_platforms = [_normalize_platform_key(p) for p in platforms if isinstance(p, str)]

        # Speed tweak for compare as well
        offers = fast_aggregate_search(product_name, platforms=selected_platforms)
        if not offers:
            offers = cached_search_all_platforms(product_name, platforms=selected_platforms)
        if not offers and selected_platforms:
            offers = fast_aggregate_search(product_name, platforms=None)

        effective_max_price = max_price if max_price is not None else budget
        def _expand_platform_filters(items: List[str]) -> set[str]:
            out = set()
            alias_map = {
                "amazon": {"amazon"},
                "flipkart": {"flipkart"},
                "meesho": {"meesho"},
                "jiomart": {"jiomart"},
                "croma": {"croma"},
                "reliancedigital": {"reliancedigital", "reliance digital"},
                "tatacliq": {"tatacliq", "tata cliq"},
            }
            for it in items:
                key = _normalize_platform_key(it)
                if key in alias_map:
                    out.update(alias_map[key])
                else:
                    out.add(key)
            return out

        platform_filters = _expand_platform_filters(selected_platforms) if selected_platforms else (
            _expand_platform_filters(platforms) if platforms else None
        )

        filtered = filter_offers(
            offers,
            min_price,
            effective_max_price,
            min_discount_percent,
            max_delivery_days,
            min_purchase_count,
            platform_filters,
            min_rating=min_rating,
            min_review_count=min_review_count,
            require_best_seller=bool(require_best_seller) if require_best_seller is not None else None,
            require_image=bool(require_image) if require_image is not None else None,
        )

        # Respect filters strictly; do not fallback to unfiltered results when filters yield none.

        ranked = score_and_rank_offers(filtered)[: max(1, int(max_results))]
        best_offer = ranked[0] if ranked else None
        best_explanation = explain_best_offer(ranked, best_offer) if best_offer else None
        applied_filters = {
            "min_price": min_price,
            "max_price": effective_max_price,
            "min_discount_percent": min_discount_percent,
            "max_delivery_days": max_delivery_days,
            "min_purchase_count": min_purchase_count,
            "min_rating": min_rating,
            "min_review_count": min_review_count,
            "require_best_seller": bool(require_best_seller) if require_best_seller is not None else None,
            "require_image": bool(require_image) if require_image is not None else None,
            "platforms": sorted(list(platform_filters)) if platform_filters else None,
        }
        resp = {
            "ranked_offers": ranked,
            "best_offer": best_offer,
            "best_explanation": best_explanation,
            "total_offers": len(offers),
            "filtered_count": len(filtered),
            "applied_filters": {k: v for k, v in applied_filters.items() if v is not None},
        }
        if user_id is not None:
            try:
                from app.models import UserEvent
                from app.database import SessionLocal
                db = SessionLocal()
                ev = UserEvent(
                    user_id=int(user_id),
                    event_type="product_compare",
                    source="in-app",
                    query=product_name,
                    payload=json.dumps({"platforms": selected_platforms or platforms, "filters": applied_filters}),
                )
                db.add(ev)
                db.commit()
                db.close()
            except Exception:
                pass
        return resp
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print("Compare products error:", traceback.format_exc())
        return {"ranked_offers": [], "error": f"Compare failed: {e}"}


# ========== Live Deals & Notifications ==========
@router.get("/live-deals/{user_id}")
async def live_deals(
    user_id: int,
    max_terms: int = Query(6, ge=1, le=15),
    limit_per_term: int = Query(4, ge=1, le=10),
    min_discount_percent: float | None = Query(10.0, ge=0, le=100),
    db: Session = Depends(get_db),
):
    """Fetch real-time deals from multiple platforms using user interests.
    Returns:
      - current_deals: High-discount or best-seller picks across platforms
      - interest_product_offers: Offers matching user's brands/categories/subcategories
      - upcoming_deals: Items with pre-order/launch/coming soon language
    """
    # 1) Build interest profile
    txns = db.query(models.Transaction).filter_by(user_id=user_id).order_by(models.Transaction.date.desc()).limit(500).all()
    events = db.query(models.UserEvent).filter_by(user_id=user_id).order_by(models.UserEvent.ts.desc()).limit(2000).all()
    interests_tx = interest_detector.detect_interests(txns)
    interests_ev = interest_detector.detect_interests_from_events(events)
    interests = interest_detector.merge_interests(interests_tx, interests_ev)

    # 2) Build search terms: recent product queries + top brands + subcategories + categories
    recent_queries = [
        (e.query or "").strip()
        for e in events
        if e and (e.event_type in ("product_search", "product_compare") ) and e.query
    ]
    recent_terms = []
    seen = set()
    for q in recent_queries:
        k = q.lower()
        if k and k not in seen:
            recent_terms.append(q)
            seen.add(k)
        if len(recent_terms) >= 3:
            break
    brand_terms = [b.get("brand") for b in (interests.get("brands") or []) if b.get("brand")][:3]
    sub_terms = []
    for arr in (interests.get("subcategories") or {}).values():
        for it in (arr or [])[:2]:
            nm = it.get("name")
            if nm:
                sub_terms.append(nm)
    sub_terms = sub_terms[:4]
    cat_terms = [c.get("category") for c in (interests.get("categories") or []) if c.get("category")][:2]

    terms = []
    def add_term(t: str):
        if not t:
            return
        k = t.strip().lower()
        if not k:
            return
        if k not in {x.lower(): None for x in terms}:
            terms.append(t.strip())

    for lst in (recent_terms, brand_terms, sub_terms, cat_terms):
        for t in lst:
            add_term(t)
    terms = terms[:max_terms]

    # Helper: dedupe by link
    def dedupe_offers(items: list[dict]) -> list[dict]:
        out = []
        seen_links = set()
        for o in items:
            link = (o.get("link") or o.get("url") or "").strip()
            if not link:
                key = (o.get("vendor"), o.get("name"))
            else:
                key = link
            if key in seen_links:
                continue
            seen_links.add(key)
            out.append(o)
        return out

    # 3) Query platforms for each term
    # Use cached, parallel searches for speed. We cap workers to avoid local resource exhaustion.
    aggregated: list[dict] = []
    try:
        import concurrent.futures as _cf
        max_workers = min(4, max(1, len(terms)))
        futures = []
        with _cf.ThreadPoolExecutor(max_workers=max_workers) as ex:
            for term in terms:
                # use fast aggregator (falls back internally when needed)
                futures.append(ex.submit(fast_aggregate_search, term, None))
            # collect with short per-future timeout to keep response snappy
            for fut in _cf.as_completed(futures, timeout=max(10, len(futures) * 3)):
                try:
                    offers = fut.result()
                    if not offers:
                        continue
                    offers = offers[: limit_per_term]
                    aggregated.extend(offers)
                except Exception:
                    continue
    except Exception:
        # Fallback to sequential search if parallel attempt fails
        for term in terms:
            try:
                offers = fast_aggregate_search(term, None)
                offers = offers[: limit_per_term]
                aggregated.extend(offers)
            except Exception:
                continue
    aggregated = dedupe_offers(aggregated)

    # 4) Enrich + classify
    def normalize_title(o: dict) -> str:
        return (o.get("title") or o.get("name") or o.get("product_name") or "").lower()

    cats = [c.get('category','').lower() for c in interests.get('categories', [])]
    brands = [b.get('brand','').lower() for b in interests.get('brands', [])]
    subs = set()
    for top, arr in (interests.get('subcategories') or {}).items():
        for it in arr:
            nm = (it.get('name') or '').lower()
            if nm:
                subs.add(nm)

    def is_interest_match(o: dict) -> bool:
        t = normalize_title(o)
        if not t:
            return False
        if any(b and b in t for b in brands):
            return True
        if any(s and s in t for s in subs):
            return True
        cat = (o.get('category') or '').lower()
        if cat and cat in cats:
            return True
        return False

    UPCOMING_PATTERNS = ("pre-order", "preorder", "coming soon", "launch", "releasing", "sale starts")

    def is_upcoming(o: dict) -> bool:
        t = normalize_title(o)
        if any(p in t for p in UPCOMING_PATTERNS):
            return True
        desc = (o.get('description') or '').lower()
        if any(p in desc for p in UPCOMING_PATTERNS):
            return True
        return False

    def discount_pct(o: dict) -> float:
        v = o.get('discount_percent')
        try:
            if v is None:
                return 0.0
            return float(v)
        except Exception:
            return 0.0

    current_deals = []
    interest_offers = []
    upcoming_deals = []

    for o in aggregated:
        try:
            # Reasons
            reasons = []
            t = normalize_title(o)
            if any(b and b in t for b in brands):
                reasons.append('brand match')
            if any(s and s in t for s in subs):
                reasons.append('subcategory match')
            if (o.get('category') or '').lower() in cats:
                reasons.append('category match')

            # current deals (discount or popular badges)
            if (min_discount_percent is not None and discount_pct(o) >= float(min_discount_percent)) or o.get('best_seller'):
                current_deals.append({**o, 'reasons': reasons})

            # interest-linked product offers
            if is_interest_match(o):
                interest_offers.append({**o, 'reasons': reasons})

            # upcoming
            if is_upcoming(o):
                upcoming_deals.append({**o, 'reasons': reasons})
        except Exception:
            continue

    # Light ranking: price asc for deals, preserve others
    def price_val(obj):
        try:
            p = obj.get('price')
            if p is None:
                return float('inf')
            return float(str(p).replace('₹','').replace(',','').strip())
        except Exception:
            return float('inf')

    current_deals = sorted(dedupe_offers(current_deals), key=price_val)[: 12]
    interest_offers = dedupe_offers(interest_offers)[: 18]
    upcoming_deals = dedupe_offers(upcoming_deals)[: 12]

    return {
        'user_id': user_id,
        'terms_used': terms,
        'counts': {
            'current_deals': len(current_deals),
            'interest_offers': len(interest_offers),
            'upcoming_deals': len(upcoming_deals),
        },
        'current_deals': current_deals,
        'interest_product_offers': interest_offers,
        'upcoming_deals': upcoming_deals,
        # Note for future: integrate external price APIs here if provided (Flipkart/Amazon affiliates or price-compare APIs)
    }

# Delete order endpoint
@router.delete("/delete-order/{order_id}")
def delete_order(order_id: int, db: Session = Depends(get_db)):
    prod = db.query(Product).filter_by(id=order_id).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Order not found")
    prod.is_deleted = 1
    db.commit()
    return {"message": "Order deleted"}


@router.post("/connect-email")
async def connect_email_account(credentials: Dict):
    """
    Connect user email account for automatic transaction import
    """
    email_addr = credentials.get('email')
    password = credentials.get('password')
    provider = credentials.get('provider', 'gmail')
    
    return {
        "success": True,
        "message": "Email connection simulated. Implement actual logic as needed."
    }

@router.get("/personalized-offers/{user_id}")
async def get_personalized_offers(user_id: int, db: Session = Depends(get_db)):
    """
    Get personalized offers based on detected user interests from transactions.
    """
    # Load recent transactions for the user
    txns = db.query(models.Transaction).filter_by(user_id=user_id).order_by(models.Transaction.date.desc()).limit(500).all()
    # Detect interests from transactions + user events
    events = db.query(models.UserEvent).filter_by(user_id=user_id).order_by(models.UserEvent.ts.desc()).limit(2000).all()
    interests_tx = interest_detector.detect_interests(txns)
    interests_ev = interest_detector.detect_interests_from_events(events)
    interests = interest_detector.merge_interests(interests_tx, interests_ev)

    # Get all available offers (mock or scraped)
    all_offers = offer_tracker.get_real_time_offers()

    # Personalized recommendations
    personalized = interest_detector.get_personalized_recommendations(interests, all_offers)

    return {
        "user_id": user_id,
        "total_offers": len(all_offers),
        "interests": interests,
        "personalized_offers": personalized,
        "recommendation_count": len(personalized)
    }

@router.post("/notify-interest-offers/{user_id}")
async def notify_interest_offers(
    user_id: int,
    phone: str | None = Query(None, description="Destination phone number for SMS (E.164)"),
    limit: int = Query(3, ge=1, le=10),
    db: Session = Depends(get_db),
):
    """
    Trigger notifications for top personalized offers. If Twilio is configured, sends SMS;
    always returns the selected offers for dashboard notifications.
    """
    txns = db.query(models.Transaction).filter_by(user_id=user_id).order_by(models.Transaction.date.desc()).limit(500).all()
    interests = interest_detector.detect_interests(txns)
    all_offers = offer_tracker.get_real_time_offers()
    personalized = interest_detector.get_personalized_recommendations(interests, all_offers)[:limit]

    sent = []
    if phone:
        for offer in personalized:
            ok = notification_service.send_offer_alert(phone, offer)
            sent.append({"title": offer.get("title"), "sent": bool(ok)})

    return {
        "user_id": user_id,
        "phone": phone,
        "interests": interests,
        "offers_sent": sent,
        "offers": personalized,
    }

@router.post("/track-event")
async def track_event(
    user_id: int,
    event_type: str,
    source: str = Query("in-app"),
    url: str | None = None,
    domain: str | None = None,
    query: str | None = None,
    payload: Dict | None = None,
    db: Session = Depends(get_db),
):
    from app.models import UserEvent
    try:
        ev = UserEvent(
            user_id=user_id,
            event_type=event_type[:50],
            source=source[:20],
            url=(url or None),
            domain=(domain or None),
            query=(query or None),
            payload=(None if payload is None else json.dumps(payload)),
        )
        db.add(ev)
        db.commit()
        return {"status": "ok", "event_id": ev.id}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/scan-chrome-history")
async def scan_chrome(
    user_id: int,
    profile: str = Query("Default"),
    limit: int = Query(5000, ge=100, le=50000),
    db: Session = Depends(get_db),
):
    """Incrementally scan Chrome history for a profile and persist new events.
    Returns extra diagnostics to help surface why 0 rows were added without affecting other consumers.
    """
    try:
        # Pre-flight: quick profile visibility and url count
        url_count: int | None = None
        try:
            url_count = count_history_urls(profile)
        except Exception:
            url_count = None

        # Current cursor (last processed last_visit_time)
        cursor_val = None
        try:
            from app.models import EventIngestionCursor
            src_key = f"chrome:{profile}"
            cur = db.query(EventIngestionCursor).filter_by(user_id=user_id, source=src_key).first()
            cursor_val = cur.cursor if cur and cur.cursor else None
        except Exception:
            cursor_val = None

        before_events = None
        try:
            before_events = db.query(models.UserEvent).filter_by(user_id=user_id).count()
        except Exception:
            pass

        added = scan_chrome_history(db, user_id=user_id, profile_name=profile, max_rows=limit)

        after_events = None
        try:
            after_events = db.query(models.UserEvent).filter_by(user_id=user_id).count()
        except Exception:
            pass

        resp = {
            "status": "ok",
            "added": added,
            "profile": profile,
            # Extra, optional diagnostics (UI can ignore safely)
            "url_count": url_count,
            "cursor": cursor_val,
            "event_count_before": before_events,
            "event_count_after": after_events,
        }
        if (url_count == 0) or (url_count is None):
            resp["note"] = "Chrome History DB not found or unreadable for this profile. Ensure Chrome is installed, correct profile is selected, and the file isn't locked."
        elif added == 0:
            resp["note"] = "No new history rows after last cursor. Try increasing limit or switching profile."
        return resp
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/chrome-profiles")
async def chrome_profiles():
    """List available local Chrome profiles that have a History DB."""
    profiles = list_chrome_profiles()
    return {"profiles": profiles}

@router.get("/chrome-profile-info")
async def chrome_profile_info(profile: str = Query("Default")):
    """Return basic info for a Chrome profile's History DB, including url count."""
    try:
        n = count_history_urls(profile)
        return {"profile": profile, "url_count": n}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/interests/{user_id}")
async def get_interests(user_id: int, db: Session = Depends(get_db)):
    """Return detected interests from transactions + persisted user events."""
    txns = db.query(models.Transaction).filter_by(user_id=user_id).order_by(models.Transaction.date.desc()).limit(500).all()
    events = db.query(models.UserEvent).filter_by(user_id=user_id).order_by(models.UserEvent.ts.desc()).limit(5000).all()
    interests_tx = interest_detector.detect_interests(txns)
    interests_ev = interest_detector.detect_interests_from_events(events)
    interests = interest_detector.merge_interests(interests_tx, interests_ev)
    return {"user_id": user_id, "interests": interests, "tx_count": len(txns), "event_count": len(events)}

@router.get("/interest-feed/{user_id}")
async def interest_feed(user_id: int, limit: int = Query(5, ge=1, le=20), db: Session = Depends(get_db)):
    """Return top personalized offers with simple reason tags to show as dashboard notifications."""
    txns = db.query(models.Transaction).filter_by(user_id=user_id).order_by(models.Transaction.date.desc()).limit(500).all()
    events = db.query(models.UserEvent).filter_by(user_id=user_id).order_by(models.UserEvent.ts.desc()).limit(2000).all()
    interests_tx = interest_detector.detect_interests(txns)
    interests_ev = interest_detector.detect_interests_from_events(events)
    interests = interest_detector.merge_interests(interests_tx, interests_ev)
    all_offers = offer_tracker.get_real_time_offers()
    personalized = interest_detector.get_personalized_recommendations(interests, all_offers)[:limit]

    cats = [c.get('category','').lower() for c in interests.get('categories', [])]
    brands = [b.get('brand','').lower() for b in interests.get('brands', [])]
    subs = set()
    for top, arr in (interests.get('subcategories') or {}).items():
        for it in arr:
            nm = (it.get('name') or '').lower()
            if nm:
                subs.add(nm)

    enriched = []
    for offer in personalized:
        title = (offer.get('title') or offer.get('name') or '').lower()
        reasons = []
        if title:
            if any(b in title for b in brands):
                reasons.append('brand match')
            if any(s in title for s in subs):
                reasons.append('subcategory match')
        if (offer.get('category') or '').lower() in cats:
            reasons.append('category match')
        enriched.append({**offer, 'reasons': reasons[:2]})

    return {
        'user_id': user_id,
        'count': len(enriched),
        'notifications': enriched,
    }

@router.post("/send-test-alert")
async def send_test_alert(alert_data: Dict):
    """
    Send test alert to user
    """
    try:
        user_phone = alert_data.get('phone_number')
        message = alert_data.get('message', 'Test alert from EconoMind')
        
        success = notification_service.send_sms_alert(user_phone, message)
        
        return {
            "success": success,
            "message": "Test alert sent" if success else "Failed to send alert"
        }
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

from fastapi import Query

@router.get("/fetch-amazon-orders")
def get_amazon_orders(count: int = Query(5, ge=1, le=50)):
    """
    Developer endpoint: Launches browser for manual Amazon login and scrapes order details.
    """
    orders = fetch_amazon_orders(count=count)
    return {"orders": orders}


# ========== Settings & Scheduling ==========
@router.get("/settings/{user_id}")
async def get_user_settings(user_id: int, db: Session = Depends(get_db)):
    s = db.query(models.UserSettings).filter_by(user_id=user_id).first()
    if not s:
        # Create defaults lazily
        s = models.UserSettings(user_id=user_id)
        db.add(s)
        db.commit()
        db.refresh(s)
    return {
        "user_id": s.user_id,
        "chrome_daily_scan_enabled": bool(s.chrome_daily_scan_enabled or 0),
        "chrome_profile": s.chrome_profile or "Default",
        "chrome_scan_limit": s.chrome_scan_limit or 5000,
    }


@router.post("/settings/{user_id}")
async def update_user_settings(user_id: int, payload: Dict, db: Session = Depends(get_db)):
    s = db.query(models.UserSettings).filter_by(user_id=user_id).first()
    if not s:
        s = models.UserSettings(user_id=user_id)
        db.add(s)
    # Update fields from payload if present
    if "chrome_daily_scan_enabled" in payload:
        s.chrome_daily_scan_enabled = 1 if payload.get("chrome_daily_scan_enabled") else 0
    if "chrome_profile" in payload and isinstance(payload.get("chrome_profile"), str):
        s.chrome_profile = payload.get("chrome_profile")[:100]
    if "chrome_scan_limit" in payload:
        try:
            val = int(payload.get("chrome_scan_limit"))
            s.chrome_scan_limit = max(100, min(50000, val))
        except Exception:
            pass
    db.commit()
    return {
        "status": "ok",
        "settings": {
            "user_id": s.user_id,
            "chrome_daily_scan_enabled": bool(s.chrome_daily_scan_enabled or 0),
            "chrome_profile": s.chrome_profile or "Default",
            "chrome_scan_limit": s.chrome_scan_limit or 5000,
        }
    }


@router.post("/run-daily-scan-now/{user_id}")
async def run_daily_scan_now(user_id: int, db: Session = Depends(get_db)):
    s = db.query(models.UserSettings).filter_by(user_id=user_id).first()
    profile = s.chrome_profile if s else "Default"
    limit = s.chrome_scan_limit if s else 5000
    try:
        added = scan_chrome_history(db, user_id=user_id, profile_name=profile, max_rows=limit)
        return {"status": "ok", "added": added, "profile": profile}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/interest-profile/{user_id}")
async def get_interest_profile(user_id: int, db: Session = Depends(get_db)):
    """Return the last persisted interest snapshot if available."""
    prof = db.query(models.InterestProfile).filter_by(user_id=user_id).first()
    if not prof:
        return {"user_id": user_id, "profile": None, "persisted": False}
    try:
        data = json.loads(prof.profile_json) if prof.profile_json else None
    except Exception:
        data = None
    return {"user_id": user_id, "profile": data, "persisted": True}


@router.get('/deal-stream/{user_id}')
async def deal_stream(user_id: int, interval_sec: int = Query(30, ge=5, le=300), db: Session = Depends(get_db)):
    """Server-Sent Events stream that pushes updated live-deals for a user every interval_sec seconds.
    Client can connect with EventSource in frontend.
    """
    from fastapi.responses import StreamingResponse
    import json

    async def event_generator():
        try:
            while True:
                try:
                    data = await live_deals(user_id, db=db)
                except Exception:
                    # If live_deals raises, send an empty placeholder
                    data = {"user_id": user_id, "current_deals": [], "interest_product_offers": [], "upcoming_deals": []}
                payload = json.dumps(data, default=str)
                # SSE format
                yield f"data: {payload}\n\n"
                await asyncio.sleep(interval_sec)
        except asyncio.CancelledError:
            return

    return StreamingResponse(event_generator(), media_type="text/event-stream")

# ======= Fast Deals API (server-side) =======

ALLOWED_DOMAINS = (
    'amazon.in', 'flipkart.com', 'jiomart.com', 'meesho.com', 'croma.com', 'reliancedigital.in', 'tatacliq.com',
    'ajio.com', 'nykaa.com', 'snapdeal.com'
)

PRODUCT_URL_PATTERNS = (
    '/dp/', '/gp/product/', '/gp/aw/d/', '/offer-listing/', '/p/', '/product/', 'p?pid=', '/item/', '/products/', '/buy/', 'product-detail'
)

def _domain(url: str) -> str | None:
    try:
        from urllib.parse import urlparse
        h = urlparse(url).hostname or ''
        return h.replace('www.', '')
    except Exception:
        return None

def _looks_like_product_url(url: str) -> bool:
    d = _domain(url or '')
    if not d or not any(d.endswith(ad) for ad in ALLOWED_DOMAINS):
        return False
    lower = (url or '').lower()
    if any(x in lower for x in ('/deals', '/deal', '/offers', '/offer', '/sale', '/category', '/collections')):
        return False
    return any(p.lower() in lower for p in PRODUCT_URL_PATTERNS)

def _price_value(s) -> float | None:
    try:
        if s is None:
            return None
        return float(str(s).replace('₹','').replace(',','').strip())
    except Exception:
        return None

def _interest_terms_for_user(user_id: int, max_items: int = 12) -> list[str]:
    """Return prioritized search terms derived from the user's persisted interest snapshot."""
    terms: list[str] = []
    seen: set[str] = set()
    try:
        from app.database import SessionLocal
        db = SessionLocal()
        prof = db.query(models.InterestProfile).filter_by(user_id=user_id).first()
        db.close()
        if not prof or not prof.profile_json:
            return []
        data = json.loads(prof.profile_json)
    except Exception:
        return []

    if not isinstance(data, dict):
        return []

    def _score(item: dict) -> float:
        for key in ('score', 'total_spent', 'amount'):
            val = item.get(key)
            try:
                return float(val)
            except Exception:
                continue
        return 0.0

    def _push(term: str):
        clean = (term or '').strip()
        if not clean:
            return
        key = clean.lower()
        if key in seen:
            return
        seen.add(key)
        terms.append(clean)

    categories = data.get('categories') or []
    subcats = data.get('subcategories') or {}
    brands = data.get('brands') or []

    sorted_cats = sorted(categories, key=_score, reverse=True)
    for cat in sorted_cats:
        cat_name = (cat.get('category') or cat.get('name') or '').strip()
        if not cat_name:
            continue
        _push(cat_name)
        subs = subcats.get(cat_name.lower()) or subcats.get(cat_name) or []
        sorted_subs = sorted(subs, key=_score, reverse=True)
        for sub in sorted_subs[:3]:
            sub_name = (sub.get('name') or sub.get('subcategory') or '').strip()
            if not sub_name:
                continue
            term = sub_name if cat_name.lower() in sub_name.lower() else f"{sub_name} {cat_name}"
            _push(term)
            if len(terms) >= max_items:
                return terms
        if len(terms) >= max_items:
            return terms

    sorted_brands = sorted(brands, key=_score, reverse=True)
    for brand in sorted_brands:
        brand_name = (brand.get('brand') or brand.get('name') or '').strip()
        if not brand_name:
            continue
        _push(f"{brand_name} deals")
        if len(terms) >= max_items:
            break
        _push(f"{brand_name} offers")
        if len(terms) >= max_items:
            break

    return terms[:max_items]

def _fetch_serp_shopping(term: str, api_key: str, timeout: float = 8.0, debug: bool = False) -> dict:
    params = {
        'engine': 'google_shopping',
        'q': term,
        'gl': 'in',
        'hl': 'en',
        'num': '10',
        'api_key': api_key,
    }
    url = "https://serpapi.com/search.json"
    debug_info = {
        'query': term,
        'params': params,
    }
    try:
        res = requests.get(url, params=params, timeout=timeout, headers={'User-Agent': 'Mozilla/5.0 (EconoMind Deals bot)'})
        debug_info['status_code'] = res.status_code
        debug_info['ratelimit_remaining'] = res.headers.get('x-search-usage') or res.headers.get('x-search-quota')
        res.raise_for_status()
        data = res.json()
    except Exception as exc:
        debug_info['error'] = str(exc)
        return {'items': [], 'debug': debug_info}
    raw = data.get('shopping_results') or []
    items = []
    debug_info.update({
        'raw_count': len(raw),
        'keys': list(data.keys())[:15],
        'serp_error': data.get('error'),
    })
    for r in raw:
        link = r.get('product_link') or r.get('link') or ''
        if not link:
            continue
        dom = _domain(link)
        # Relax filtering: include if domain is allowed even if URL pattern not matched,
        # but still skip obviously generic listing pages.
        is_allowed_domain = dom and any(dom.endswith(ad) for ad in ALLOWED_DOMAINS)
        is_generic = any(x in link.lower() for x in ('/deals','/deal','/offers','/offer','/sale','/category','/collections'))
        if not is_allowed_domain or is_generic:
            # If strict product pattern matches we still allow (handles redirect URLs sometimes)
            if not _looks_like_product_url(link):
                # last resort: allow when debug enabled so user can inspect
                if not debug:
                    continue
        title = r.get('title') or 'Product'
        price = r.get('extracted_price')
        if price is None and isinstance(r.get('price'), str):
            price = _price_value(r.get('price'))
        original_price = r.get('extracted_old_price')
        if original_price is None and isinstance(r.get('old_price'), str):
            original_price = _price_value(r.get('old_price'))
        discount_percent = None
        if price and original_price and original_price > 0:
            try:
                discount_percent = round((original_price - price) / original_price * 100)
            except Exception:
                discount_percent = None
        delivery_info = r.get('delivery') or r.get('shipping') or r.get('delivery_info')
        vendor = dom or (r.get('source') or '')
        items.append({
            'name': title,
            'title': title,
            'vendor': vendor,
            'platform': vendor,
            'price': price if price is not None else r.get('price'),
            'original_price': original_price,
            'discount_percent': discount_percent,
            'rating': r.get('rating'),
            'review_count': r.get('reviews'),
            'image': r.get('thumbnail'),
            'link': link,
            'delivery_info': delivery_info,
            'shipping': r.get('shipping'),
            'reasons': [f'Shopping: {term}'],
        })
    # Attach a special attribute for diagnostics (lengths) to returned list object via wrapper
    if debug:
        debug_info['sample_titles'] = [i['title'] for i in items[:5]]
    return {'items': items, 'debug': debug_info}

@router.get("/deals-api/{user_id}")
def deals_api(user_id: int,
              max_terms: int = Query(5, ge=1, le=15),
              limit_per_term: int = Query(8, ge=1, le=20),
              debug: int = Query(0, description="1=include raw serp provider diagnostics")):
    """Simplified SERP-only deals endpoint.

    Removes clustering, expansions and heavy filtering. For each interest term (plus a
    few fallbacks) we call SerpAPI Google Shopping provider directly and take the first
    `limit_per_term` results. If no SERP key is configured returns empty list quickly.
    """
    from app.services.product_providers import provider_serpapi_google_shopping
    serp_key = app_config.config.SERP_API_KEY
    if not serp_key:
        return {
            'user_id': user_id,
            'terms_used': [],
            'deals': [],
            'counts': {'serp_key_missing': 1},
            'took_ms': 0,
            'serp_used': False,
            'note': 'SERP_API_KEY not set.'
        }
    # Ensure provider sees the key via environment to avoid mismatch between config and provider lookup
    try:
        if os.environ.get('SERPAPI_KEY') != serp_key:
            os.environ['SERPAPI_KEY'] = serp_key
        # Ensure SerpAPI provider is enabled
        os.environ['PRODUCT_API_ENABLE_SERPAPI'] = '1'
    except Exception:
        pass

    # Collect interest-driven terms and recent queries
    interest_terms = _interest_terms_for_user(user_id, max_items=max_terms * 2)
    recent_queries: list[str] = []
    try:
        from app.database import SessionLocal
        db = SessionLocal()
        events = db.query(models.UserEvent).filter_by(user_id=user_id).order_by(models.UserEvent.ts.desc()).limit(50).all()
        seenq = set()
        for e in events:
            if e and e.event_type in ("product_search","product_compare") and e.query:
                q = (e.query or '').strip()
                if q and q.lower() not in seenq:
                    recent_queries.append(q)
                    seenq.add(q.lower())
            if len(recent_queries) >= 5:
                break
        db.close()
    except Exception:
        pass
    # Add a few generic fallbacks
    fallbacks = ["mobile phone", "laptop", "smartwatch", "earbuds", "television"]
    merged = []
    seen: set[str] = set()
    for source in (interest_terms, recent_queries, fallbacks):
        for t in source:
            if len(merged) >= max_terms:
                break
            clean = (t or '').strip()
            if not clean:
                continue
            low = clean.lower()
            if low in seen:
                continue
            merged.append(clean)
            seen.add(low)
        if len(merged) >= max_terms:
            break

    start = time.time()
    deals_all: list[dict] = []
    deals_india: list[dict] = []
    provider_debug: list[dict] = []
    for term in merged:
        raw = provider_serpapi_google_shopping(term)[:limit_per_term]
        if debug:
            provider_debug.append({'term': term, 'returned': len(raw)})
        for r in raw:
            # provider_serpapi_google_shopping already normalizes keys; keep graceful fallbacks
            link = r.get('link') or r.get('product_link') or ''
            dom = _domain(link) or ''
            currency = r.get('currency')
            if not currency:
                raw_txt = r.get('price_raw') or ''
                if isinstance(raw_txt, str) and ('$' in raw_txt or 'USD' in raw_txt.upper() or dom.endswith('.com') and dom not in ('amazon.in','flipkart.com','myntra.com','ajio.com','reliancedigital.in','croma.com','tatacliq.com','nykaa.com')):
                    currency = 'USD'
                elif dom.endswith('.in') or '₹' in raw_txt or 'INR' in raw_txt.upper():
                    currency = 'INR'
            # Skip or convert USD prices based on env flags
            if currency == 'USD':
                convert = (os.environ.get('USD_TO_INR_CONVERT', '0') == '1')
                if not convert:
                    # ignore USD entries
                    continue
                try:
                    rate = float(os.environ.get('USD_TO_INR_RATE', '83.0'))
                except Exception:
                    rate = 83.0
                price_val = r.get('price') if isinstance(r.get('price'), (int, float)) else None
                orig_val = r.get('original_price') if isinstance(r.get('original_price'), (int, float)) else None
                if price_val is None:
                    continue  # can't safely convert
                r_price = round(price_val * rate, 2)
                r_orig = round(orig_val * rate, 2) if isinstance(orig_val, (int, float)) else None
            else:
                r_price = r.get('price') or r.get('extracted_price')
                r_orig = r.get('original_price') or r.get('extracted_old_price') or r.get('old_price')

            mapped = {
                'title': r.get('title') or r.get('name') or term,
                'name': r.get('name') or r.get('title') or term,
                'vendor': r.get('vendor') or r.get('source') or r.get('merchant') or r.get('domain') or '',
                'platform': r.get('platform') or r.get('vendor') or r.get('source') or '',
                'price': r_price,
                'original_price': r_orig,
                'image': r.get('image') or r.get('thumbnail'),
                'link': link,
                'rating': r.get('rating'),
                'review_count': r.get('review_count') or r.get('reviews'),
                'discount_percent': r.get('discount_percent'),
                'reasons': [f'SerpAPI: {term}'],
                'currency': currency,
            }
            deals_all.append(mapped)
            if link:
                d = _domain(link) or ''
                if any(d.endswith(ad) for ad in ALLOWED_DOMAINS):
                    # Only include entries with INR (or converted USD when enabled)
                    if currency != 'USD' or os.environ.get('USD_TO_INR_CONVERT','0') == '1':
                        deals_india.append(mapped)

    # Prefer India-filtered results; if none, fallback to INR-only from all results
    deals = deals_india if len(deals_india) > 0 else [d for d in deals_all if d.get('currency') != 'USD']
    took_ms = int((time.time() - start) * 1000)
    return {
        'user_id': user_id,
        'terms_used': merged,
        'deals': deals[: max_terms * limit_per_term],
        'counts': {
            'terms': len(merged),
            'deals_total': len(deals),
            'serp_used': 1,
        },
        'took_ms': took_ms,
        'serp_used': True,
        **({'debug_info': provider_debug} if debug else {}),
    }

# ---------------------------------------------------------------
# Product Search Alpha (Direct SERP API - India E-commerce only)
# ---------------------------------------------------------------
@router.get("/product-search-alpha")
def product_search_alpha(
    q: str = Query(..., min_length=2, description="Product search query"),
    limit: int = Query(12, ge=1, le=50, description="Max results to return"),
    debug: int = Query(0, description="1=include raw serp diagnostics"),
    # Advanced filters (subset aligned with search tab)
    platform: str = Query("all", description="Platform to filter: all|amazon|flipkart|meesho|jiomart|croma|reliancedigital|tatacliq"),
    platforms: List[str] | None = Query(None, description="Optional list of platforms for custom selection"),
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    min_discount_percent: float | None = Query(None, ge=0, le=100),
    max_delivery_days: int | None = Query(None, ge=0, le=30),
    min_rating: float | None = Query(None, ge=0, le=5),
    min_review_count: int | None = Query(None, ge=0),
    require_image: int | None = Query(None, description="1 to require image present"),
):
    """Direct SERP API product search (Alpha).

    Logic mirrors the fast deals SERP flow but focused on a single user query.
    It:
      * Calls SerpAPI (dedicated alpha key) for Google Shopping (India bias)
      * Normalizes price, currency, rating, reviews, image, vendor
      * Filters strictly to Indian e-commerce domains in ALLOWED_DOMAINS
      * Skips non-INR / USD entries (unless converted in upstream config)
      * Ranks products by (review_count desc, price asc)
      * Provides a best_recommendation determined by score combining reviews & price

    Returns lightweight objects compatible with existing card styles.
    """
    import math, re, requests
    second_serp_key = "63acf11bebb540925480fbc1a30d63a9d5fba0eae9ba6ef25cc53056e54e19b4"
    primary_key = getattr(app_config.config, 'SERP_API_KEY', None) or os.environ.get('SERPAPI_KEY')
    start = time.time()

    def _fetch(query: str, api_key: str | None) -> list[dict]:
        if not api_key:
            return []
        try:
            params = {
                'engine': 'google_shopping', 'q': query, 'api_key': api_key,
                'gl': 'in', 'hl': 'en', 'google_domain': 'google.co.in', 'location': 'India', 'num': 80,
            }
            resp = requests.get('https://serpapi.com/search.json', params=params, timeout=8.0)
            if resp.status_code != 200:
                return []
            data = resp.json()
            products = data.get('shopping_results') or []
            offers: list[dict] = []
            for p in products:
                try:
                    link = p.get('link') or p.get('product_link') or ''
                    if not link:
                        continue
                    dom = _domain(link) or ''
                    title = p.get('title') or p.get('product_title')
                    price_text = p.get('price') or p.get('price_str') or ''
                    price_val = None
                    if isinstance(p.get('extracted_price'), (int, float)):
                        price_val = float(p.get('extracted_price'))
                    if price_val is None and isinstance(price_text, str):
                        m = re.search(r'([\d,]+(?:\.\d+)?)', price_text)
                        if m:
                            try:
                                price_val = float(m.group(1).replace(',', ''))
                            except Exception:
                                pass
                    # Old/original price parsing
                    old_price_text = p.get('old_price') or p.get('price_before_discount') or p.get('price_old') or ''
                    orig_val = None
                    if isinstance(p.get('extracted_old_price'), (int, float)):
                        orig_val = float(p.get('extracted_old_price'))
                    elif isinstance(old_price_text, str):
                        m_old = re.search(r'([\d,]+(?:\.\d+)?)', old_price_text)
                        if m_old:
                            try:
                                orig_val = float(m_old.group(1).replace(',', ''))
                            except Exception:
                                pass
                    currency = None
                    if '₹' in price_text or 'INR' in price_text.upper() or dom.endswith('.in'):
                        currency = 'INR'
                    rating = p.get('rating')
                    reviews = p.get('reviews') if isinstance(p.get('reviews'), (int, float)) else None
                    if reviews is None and isinstance(p.get('reviews'), str):
                        m_rev = re.search(r'(\d+)', p.get('reviews'))
                        if m_rev:
                            try:
                                reviews = int(m_rev.group(1))
                            except Exception:
                                pass
                    image = p.get('thumbnail') or p.get('image')
                    vendor = p.get('source') or p.get('merchant') or dom
                    delivery_info = p.get('delivery') or None
                    # Compute discount percent if possible
                    discount_percent = None
                    if isinstance(orig_val, (int, float)) and isinstance(price_val, (int, float)) and orig_val > 0 and price_val <= orig_val:
                        try:
                            discount_percent = round((orig_val - price_val) / orig_val * 100)
                        except Exception:
                            discount_percent = None
                    if title and price_val is not None:
                        offers.append({
                            'title': title, 'name': title, 'vendor': vendor, 'platform': vendor,
                            'price': price_val, 'price_raw': price_text, 'currency': currency,
                            'original_price': orig_val, 'old_price_raw': old_price_text,
                            'discount_percent': discount_percent,
                            'link': link, 'image': image, 'rating': rating, 'review_count': reviews,
                            'delivery_info': delivery_info,
                            'reasons': ['Alpha SERP'],
                        })
                except Exception:
                    continue
            return offers
        except Exception:
            return []

    # Try second key first; fallback to primary key if no results
    raw_offers = _fetch(q, second_serp_key)
    if len(raw_offers) == 0:
        fallback = _fetch(q, primary_key)
        raw_offers = fallback if fallback else raw_offers
    serp_meta = {'initial': len(raw_offers)} if debug else None

    # Normalize platform filters
    def _normalize_platform_key(p: str) -> str:
        p = (p or "").strip().lower()
        if p in ("reliance", "reliance digital", "reliance-digital"):
            return "reliancedigital"
        if p in ("tata", "tata cliq", "tata-cliq"):
            return "tatacliq"
        return p

    platform_filters: set[str] | None = None
    if platform and platform.strip().lower() != "all":
        platform_filters = {_normalize_platform_key(platform)}
    elif platforms:
        platform_filters = {_normalize_platform_key(p) for p in platforms if isinstance(p, str)}

    # Domain + INR filtering replicating deals logic
    filtered = []
    for r in raw_offers:
        link = r.get('link') or ''
        dom = _domain(link) or ''
        if not dom or not any(dom.endswith(d) for d in ALLOWED_DOMAINS):
            continue
        cur = r.get('currency')
        if cur and cur != 'INR':
            continue
        price_val = r.get('price')
        if not isinstance(price_val, (int, float)):
            continue
        # Platform filter by domain keyword (matches our internal keys)
        if platform_filters:
            dom_key = _normalize_platform_key(dom.split('.')[-2] if '.' in dom else dom)
            alias_map = {
                'reliance': 'reliancedigital',
            }
            dom_key2 = alias_map.get(dom_key, dom_key)
            if dom_key2 not in platform_filters:
                continue
        filtered.append(r)
    if not filtered:
        filtered = raw_offers[:]

    # Derive delivery_days from delivery_info when possible
    def _derive_delivery_days(info: str | None) -> int | None:
        if not info:
            return None
        s = str(info).lower()
        if 'same-day' in s or 'same day' in s or 'today' in s:
            return 0
        if 'tomorrow' in s:
            return 1
        import re, datetime
        m = re.search(r'(\d+)\s*day', s)
        if m:
            try:
                return max(0, int(m.group(1)))
            except Exception:
                return None
        m2 = re.search(r'by\s+(\d{1,2})\s*([a-zA-Z]+)', s)
        if m2:
            try:
                day = int(m2.group(1))
                mon = m2.group(2)[:3].title()
                now = datetime.datetime.now()
                try_date = datetime.datetime.strptime(f"{day} {mon} {now.year}", "%d %b %Y")
                delta = (try_date.date() - now.date()).days
                return max(0, delta)
            except Exception:
                return None
        return None

    for it in filtered:
        if it.get('delivery_days') is None:
            dd = _derive_delivery_days(it.get('delivery_info'))
            if dd is not None:
                it['delivery_days'] = dd

    # Apply advanced filters
    def _matches_filters(i: dict) -> bool:
        try:
            p = float(i.get('price')) if i.get('price') is not None else None
        except Exception:
            p = None
        if min_price is not None and (p is None or p < float(min_price)):
            return False
        if max_price is not None and (p is None or p > float(max_price)):
            return False
        if min_discount_percent is not None:
            dp = i.get('discount_percent')
            try:
                dpv = float(dp) if dp is not None else None
            except Exception:
                dpv = None
            if dpv is None or dpv < float(min_discount_percent):
                return False
        if max_delivery_days is not None:
            dd = i.get('delivery_days')
            try:
                ddv = int(dd) if dd is not None else None
            except Exception:
                ddv = None
            if ddv is None or ddv > int(max_delivery_days):
                return False
        if min_rating is not None:
            rt = i.get('rating')
            try:
                rtv = float(rt) if rt is not None else None
            except Exception:
                rtv = None
            if rtv is None or rtv < float(min_rating):
                return False
        if min_review_count is not None:
            rc = i.get('review_count')
            try:
                rcv = int(rc) if rc is not None else None
            except Exception:
                rcv = None
            if rcv is None or rcv < int(min_review_count):
                return False
        if require_image is not None and int(require_image) == 1:
            img = (i.get('image') or '').strip()
            if not img:
                return False
        return True

    filtered = [i for i in filtered if _matches_filters(i)]

    # Compute score using reviews, discount and price benefit (best appears first)
    if filtered:
        max_price = max(r['price'] for r in filtered if isinstance(r.get('price'), (int, float))) or 1.0
        def _score(i: dict) -> float:
            rev = i.get('review_count') or 0
            if not isinstance(rev, (int, float)):
                try:
                    rev = int(rev)
                except Exception:
                    rev = 0
            price = i.get('price') or max_price
            discount_pct = i.get('discount_percent') or 0
            if not isinstance(discount_pct, (int, float)):
                try:
                    discount_pct = float(discount_pct)
                except Exception:
                    discount_pct = 0
            price_benefit = max(0.0, (max_price - price) / max_price)  # 0..1
            # weights: reviews 0.6, price benefit 0.25, discount 0.15
            return (0.6 * math.log1p(rev)) + (0.25 * price_benefit) + (0.15 * (discount_pct / 100.0))

        # Attach score
        for it in filtered:
            try:
                it['score'] = round(_score(it), 4)
            except Exception:
                it['score'] = None
        ranked = sorted(filtered, key=lambda x: (x.get('score') is None, -(x.get('score') or 0)), reverse=False)[:limit]
    else:
        ranked = []

    best_reco = ranked[0] if ranked else None
    best_reco_reason = None
    best_explanation = None
    if best_reco:
        rev = best_reco.get('review_count') or 0
        price = best_reco.get('price') or 0
        disc = best_reco.get('discount_percent') or 0
        orig = best_reco.get('original_price') or None
        rating = best_reco.get('rating') or None
        vendor = best_reco.get('vendor') or best_reco.get('platform') or 'seller'
        try:
            rev = int(rev)
        except Exception:
            rev = 0
        try:
            disc = float(disc)
        except Exception:
            disc = 0.0
        try:
            price = float(price)
        except Exception:
            price = 0.0
        try:
            orig = float(orig) if orig is not None else None
        except Exception:
            orig = None
        price_saving_pct = 0.0
        try:
            price_saving_pct = round(max(0.0, (max_price - price) / max_price) * 100, 1) if max_price else 0.0
        except Exception:
            price_saving_pct = 0.0
        # Build a single, simple sentence explaining why it's best
        summary_bits = [f"it's ₹{price:,.0f} at {vendor}"]
        if isinstance(rating, (int, float)):
            summary_bits.append(f"rated {rating}★")
        if rev:
            summary_bits.append(f"with {rev:,} reviews")
        if disc and disc > 0:
            summary_bits.append(f"and {int(round(disc))}% off")
        simple_summary = "Best because " + ", ".join(summary_bits) + "."

        # Facts list for UI
        facts: list[str] = []
        facts.append(f"Price: ₹{price:,.0f}")
        if orig and orig > 0:
            facts.append(f"Original/MRP: ₹{orig:,.0f}")
        if disc and disc > 0:
            facts.append(f"Discount: {int(round(disc))}%")
        if isinstance(rating, (int, float)):
            facts.append(f"Rating: {rating}★")
        facts.append(f"Reviews: {rev:,}")
        facts.append(f"Seller: {vendor}")
        if price_saving_pct:
            facts.append(f"Cheaper than peers: {price_saving_pct}%")
        if isinstance(best_reco.get('delivery_info'), str) and best_reco.get('delivery_info'):
            facts.append(f"Delivery: {best_reco.get('delivery_info')}")

        best_reco_reason = 'Chosen by balanced score of reviews, discount, and price.'
        best_explanation = {
            'summary': simple_summary or 'Best overall value based on price, reviews and discount.',
            'facts': facts,
            'metrics': {
                'price': price,
                'original_price': orig,
                'discount_percent': disc,
                'rating': rating,
                'review_count': rev,
                'vendor': vendor,
                'price_saving_vs_peers_percent': price_saving_pct,
                'compared_with': len(filtered),
            },
            # keep factors for backward compatibility (UI can ignore weights)
            'factors': [
                {'factor': 'Reviews', 'value': rev},
                {'factor': 'Price saving vs peers (%)', 'value': price_saving_pct},
                {'factor': 'Discount (%)', 'value': disc}
            ],
        }

    # Applied filters summary
    applied_filters = {
        'platforms': sorted(list(platform_filters)) if platform_filters else None,
        'min_price': min_price,
        'max_price': max_price,
        'min_discount_percent': min_discount_percent,
        'max_delivery_days': max_delivery_days,
        'min_rating': min_rating,
        'min_review_count': min_review_count,
        'require_image': bool(require_image) if require_image is not None else None,
    }

    took_ms = int((time.time() - start) * 1000)
    return {
        'query': q,
        'results': ranked,
        'total': len(ranked),
        'took_ms': took_ms,
        'serp_used': True,
        'best_recommendation': best_reco,
        'best_reason': best_reco_reason,
        'best_explanation': best_explanation,
        'filtered_count': len(ranked),
        'applied_filters': {k: v for k, v in applied_filters.items() if v is not None},
        **({'debug_info': serp_meta} if debug else {}),
    }