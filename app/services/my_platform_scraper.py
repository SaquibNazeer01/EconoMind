import asyncio
import concurrent.futures
import requests
from bs4 import BeautifulSoup
import re
import time
import os
import json
from datetime import datetime, timedelta
from typing import Optional, Sequence, Tuple
from time import time as _time

# Simple in-memory TTL cache to speed repeated searches
_SEARCH_CACHE: dict = {}
_SEARCH_CACHE_TTL = int(os.environ.get('ECOM_SEARCH_CACHE_TTL', '60'))  # seconds

# Reuse a global requests session with connection pooling for speed
_SESSION: Optional[requests.Session] = None
try:
    _SESSION = requests.Session()
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry  # type: ignore
    adapter = HTTPAdapter(pool_connections=8, pool_maxsize=16, max_retries=Retry(total=1, backoff_factor=0.1))
    _SESSION.mount('http://', adapter)
    _SESSION.mount('https://', adapter)
except Exception:
    _SESSION = None

def cached_search_all_platforms(product_name: str, platforms: Optional[Sequence[str]] = None, ttl: Optional[int] = None) -> list[dict]:
    """Cache wrapper around search_all_platforms to avoid repeated slow scrapes within a short TTL."""
    if ttl is None:
        ttl = _SEARCH_CACHE_TTL
    key_plats = tuple(sorted([p.lower() for p in platforms])) if platforms else ('all',)
    key = (product_name.strip().lower(), key_plats)
    now = _time()
    entry = _SEARCH_CACHE.get(key)
    if entry:
        ts, value = entry
        if now - ts < ttl:
            return value
    # Miss: perform search and cache
    try:
        value = search_all_platforms(product_name, platforms=platforms)
    except Exception:
        value = []
    # Only cache non-empty results to avoid sticky empty responses
    if value:
        try:
            _SEARCH_CACHE[key] = (now, value)
        except Exception:
            pass
    return value

# -----------------------------
# Hardened Selenium driver utils
# -----------------------------
def _build_chrome_options(headless: bool = True):
    """Create a robust ChromeOptions tuned for headless scraping on Windows."""
    try:
        from selenium import webdriver
    except Exception:
        return None

    opts = webdriver.ChromeOptions()
    if headless:
        # Use the new headless for modern Chrome builds
        opts.add_argument("--headless=new")
    opts.add_argument("--disable-gpu")
    # Force software GL to avoid GPU context failures on some Windows hosts
    opts.add_argument("--use-gl=swiftshader")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--ignore-certificate-errors")
    opts.add_argument("--allow-running-insecure-content")
    opts.add_argument("--disable-software-rasterizer")
    opts.add_argument("--window-size=1366,768")
    opts.add_argument("--lang=en-IN,en;q=0.9")
    # Reduce Chrome logging noise
    opts.add_argument("--log-level=3")
    opts.add_argument("--disable-logging")
    # Speed: don't load images
    opts.add_argument("--blink-settings=imagesEnabled=false")
    # Reduce WebGL issues reported in logs
    opts.add_argument("--enable-unsafe-swiftshader")
    # Anti-bot evasions (guarded for older drivers)
    try:
        opts.add_experimental_option('excludeSwitches', ['enable-automation', 'enable-logging'])
        opts.add_experimental_option('useAutomationExtension', False)
    except Exception:
        # Older Chrome/driver may not accept these; ignore
        pass
    try:
        opts.add_argument("--disable-blink-features=AutomationControlled")
    except Exception:
        pass
    # A realistic Windows UA
    ua = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/118.0.0.0 Safari/537.36"
    )
    opts.add_argument(f"--user-agent={ua}")
    # Silence notifications/geo/popups
    prefs = {
        "profile.default_content_setting_values.notifications": 2,
        "profile.default_content_setting_values.geolocation": 2,
    }
    opts.add_experimental_option("prefs", prefs)
    # Faster navigation; we only need DOMContentLoaded
    try:
        opts.page_load_strategy = 'eager'
    except Exception:
        pass
    return opts


def _new_driver(headless: bool = True):
    """Return a Chrome driver (prefer undetected) with evasions configured."""
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service
    try:
        import undetected_chromedriver as uc  # type: ignore
    except Exception:
        uc = None
    try:
        from webdriver_manager.chrome import ChromeDriverManager
    except Exception:
        ChromeDriverManager = None

    options = _build_chrome_options(headless=headless)

    # Allow opting-in to undetected_chromedriver via env to avoid Windows file-lock issues by default
    use_uc = (os.environ.get("USE_UC", "0").strip() == "1")
    if uc is not None and use_uc:
        # undetected_chromedriver generally manages Chrome installation itself
        driver = uc.Chrome(options=options)
    else:
        if ChromeDriverManager is None:
            driver = webdriver.Chrome(options=options)
        else:
            driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

    # Remove webdriver flag
    try:
        driver.execute_cdp_cmd(
            "Page.addScriptToEvaluateOnNewDocument",
            {
                "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
            },
        )
    except Exception:
        pass

    # Faster page load when we only need DOMContentLoaded
    try:
        driver.set_page_load_timeout(20)
    except Exception:
        pass
    return driver


def _try_accept_cookies(driver):
    """Attempt to close common cookie/consent banners (OneTrust etc)."""
    from selenium.webdriver.common.by import By
    from selenium.common.exceptions import NoSuchElementException
    selectors = [
        "#onetrust-accept-btn-handler",
        "button[aria-label='accept cookies']",
        "button[aria-label='Accept all']",
        "button[aria-label='Accept All']",
        "button.cookie__accept",
        "button#acceptAllButton",
    ]
    for sel in selectors:
        try:
            btn = driver.find_element(By.CSS_SELECTOR, sel)
            if btn.is_displayed():
                btn.click()
                time.sleep(0.5)
                break
        except NoSuchElementException:
            continue
        except Exception:
            continue

# -----------------------------
# Lightweight HTTP helpers
# -----------------------------
def _fetch_html(url: str, timeout: int = 12, hdrs: dict | None = None) -> str:
    headers_hard = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/118.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-IN,en;q=0.9",
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
    }
    if hdrs:
        headers_hard.update(hdrs)
    # Cap timeout by env var for faster user-triggered searches
    try:
        env_cap = float(os.environ.get('ECOM_MAX_HTTP_TIMEOUT', '').strip() or 0) or None
    except Exception:
        env_cap = None
    actual_timeout = timeout
    if env_cap is not None:
        try:
            actual_timeout = min(timeout, int(env_cap))
        except Exception:
            try:
                actual_timeout = min(timeout, float(env_cap))
            except Exception:
                actual_timeout = timeout
    sess = _SESSION or requests
    resp = sess.get(url, timeout=actual_timeout, headers=headers_hard)
    return resp.text or ""

def _iter_dicts(obj):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _iter_dicts(v)
    elif isinstance(obj, list):
        for it in obj:
            yield from _iter_dicts(it)
    else:
        return

def _first_non_empty(*vals):
    for v in vals:
        if v is None:
            continue
        if isinstance(v, str) and not v.strip():
            continue
        return v
    return None

def _normalize_price_any(p):
    try:
        if isinstance(p, (int, float)):
            return str(int(p)) if isinstance(p, int) else str(p)
        s = str(p)
        m = re.search(r"₹\s*([\d,]+(?:\.\d+)?)", s)
        if m:
            return m.group(1).replace(",", "")
        # digits only fallback
        m = re.search(r"([\d,]+(?:\.\d+)?)", s)
        if m:
            return m.group(1).replace(',', '')
    except Exception:
        pass
    return None

def _absolutize(url: str, origin: str) -> str:
    if not url:
        return url
    if url.startswith("http://") or url.startswith("https://"):
        return url
    if not url.startswith("/"):
        url = "/" + url
    return origin.rstrip("/") + url

def _first_from_srcset(srcset: str | None) -> str | None:
    try:
        if not srcset:
            return None
        # srcset like: "https://... 1x, https://... 2x"
        parts = [p.strip() for p in str(srcset).split(',') if p.strip()]
        if not parts:
            return None
        first = parts[0]
        url = first.split()[0]
        if url and url.startswith('http'):
            return url
        return None
    except Exception:
        return None

def _clean_image_url(url: str | None, origin: str | None = None) -> str | None:
    """Normalize common lazy/relative image URLs to absolute usable form."""
    if not url:
        return None
    u = str(url).strip()
    if not u:
        return None
    if u.startswith('data:'):
        return None
    if u.startswith('//'):
        return 'https:' + u
    if u.startswith('http://') or u.startswith('https://'):
        return u
    if origin:
        try:
            return _absolutize(u, origin)
        except Exception:
            return u
    return u

def _get_image_from_container(container, anchor=None, origin: str | None = None) -> str | None:
    """Best-effort image extraction from a product card container.
    Tries <img>, then <source srcset>, then any src/srcset-like attributes.
    """
    try:
        img = None
        # Try direct <img>
        if container:
            img = container.select_one('img')
        if (not img) and anchor:
            try:
                img = anchor.select_one('img') if hasattr(anchor, 'select_one') else None
            except Exception:
                img = None
        candidate = None
        if img:
            candidate = img.get('src') or img.get('data-src')
            if not candidate:
                candidate = _first_from_srcset(img.get('srcset') or img.get('data-srcset'))
        if not candidate and container:
            # picture > source
            src = container.select_one('picture source')
            if src:
                candidate = _first_from_srcset(src.get('srcset') or src.get('data-srcset'))
        if not candidate and container:
            # Any element with src/srcset
            any_src = container.select_one('[src], [data-src], [srcset], [data-srcset]')
            if any_src:
                candidate = (
                    any_src.get('src')
                    or any_src.get('data-src')
                    or _first_from_srcset(any_src.get('srcset') or any_src.get('data-srcset'))
                )
        return _clean_image_url(candidate, origin)
    except Exception:
        return None

def _extract_rating_from_aria(container) -> float | None:
    """Try extracting rating from aria-label strings like '4.3 stars'."""
    try:
        el = container.select_one('[aria-label*="star" i]')
        if el and el.get('aria-label'):
            m = re.search(r"(\d+(?:\.\d+)?)", el.get('aria-label'))
            if m:
                return float(m.group(1))
    except Exception:
        pass
    return None

def _enrich_from_product_page(offer: dict) -> dict:
    """Fetch product detail page to enrich missing fields efficiently.
    Tries og:image and JSON-LD aggregateRating, and delivery days from page text.
    Keeps network cost low by being used on top-N static offers only.
    """
    try:
        url = offer.get('link')
        if not url:
            return offer
        html = _fetch_html(url, timeout=8)
        if not html:
            return offer
        soup = BeautifulSoup(html, 'html.parser')
        # Image via Open Graph
        if not offer.get('image'):
            try:
                og = soup.find('meta', attrs={'property': 'og:image'})
                if og and og.get('content'):
                    offer['image'] = _clean_image_url(og.get('content'))
            except Exception:
                pass
        # Rating/Reviews via JSON-LD
        if offer.get('rating') is None or offer.get('review_count') is None:
            try:
                ld_blocks = soup.find_all('script', type='application/ld+json')
                for sc in ld_blocks:
                    try:
                        data = json.loads(sc.string or sc.get_text() or '{}')
                    except Exception:
                        continue
                    for d in _iter_dicts(data):
                        ag = d.get('aggregateRating') if isinstance(d, dict) else None
                        if isinstance(ag, dict):
                            rv = ag.get('ratingValue')
                            rc = ag.get('reviewCount') or ag.get('ratingCount')
                            if offer.get('rating') is None and rv is not None:
                                try:
                                    offer['rating'] = float(rv)
                                except Exception:
                                    pass
                            if offer.get('review_count') is None and rc is not None:
                                try:
                                    offer['review_count'] = int(str(rc).replace(',', ''))
                                except Exception:
                                    pass
                            break
            except Exception:
                pass
        # Delivery days from page text
        if offer.get('delivery_days') is None:
            try:
                txt = soup.get_text(" ")
                dd = _extract_delivery_days(txt)
                if dd is not None:
                    offer['delivery_days'] = dd
            except Exception:
                pass
        return offer
    except Exception:
        return offer


_DAY_NAME_TO_INDEX = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}

_MONTH_NAME_TO_INDEX = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "sept": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}


def _try_parse_expected_date(day_name: str | None, day_str: str, month_name: str) -> tuple[str | None, int | None]:
    """Return (ISO date string 'YYYY-MM-DD', days_until) if parsable, else (None, None)."""
    try:
        day = int(day_str)
        month = _MONTH_NAME_TO_INDEX.get(month_name.lower())
        if not month:
            return None, None
        now = datetime.now()
        year = now.year
        try:
            candidate = datetime(year, month, day)
        except ValueError:
            return None, None
        if candidate.date() < now.date():
            try:
                candidate = datetime(year + 1, month, day)
            except ValueError:
                return None, None
        delta = (candidate.date() - now.date()).days
        return candidate.strftime("%Y-%m-%d"), int(delta)
    except Exception:
        return None, None


def _extract_expected_delivery(text: str | None) -> tuple[str | None, int | None]:
    """Parse phrases like 'FREE delivery Thursday, 6 November' or 'Get it by Friday, 7 June'."""
    if not text:
        return None, None
    lowered = str(text)
    # Pattern with optional day name, e.g., 'FREE delivery Thursday, 6 November'
    m = re.search(r"(?:FREE\s+delivery|Get\s+it\s+by|Delivery\s+by)\s*(?:on\s*)?(?:([A-Za-z]+),?\s*)?(\d{1,2})\s+([A-Za-z]+)", lowered, flags=re.IGNORECASE)
    if m:
        day_name = m.group(1)
        day_str = m.group(2)
        month_name = m.group(3)
        iso, days = _try_parse_expected_date(day_name, day_str, month_name)
        return iso, days
    # Simpler 'by Tomorrow'/'by Today'
    if re.search(r"\bTomorrow\b", lowered, flags=re.IGNORECASE):
        now = datetime.now()
        dt = now + timedelta(days=1)
        return dt.strftime("%Y-%m-%d"), 1
    if re.search(r"\bToday\b", lowered, flags=re.IGNORECASE):
        now = datetime.now()
        return now.strftime("%Y-%m-%d"), 0
    return None, None


def _extract_order_within(text: str | None) -> tuple[str | None, int | None]:
    """Parse 'Order within 2 hrs 30 mins' -> ('2 hrs 30 mins', 150)."""
    if not text:
        return None, None
    m = re.search(r"Order\s+within\s+((?:\d+\s*hrs?)?\s*(?:\d+\s*mins?)?)", str(text), flags=re.IGNORECASE)
    if not m:
        return None, None
    label = re.sub(r"\s+", " ", m.group(1).strip())
    hrs = 0
    mins = 0
    mh = re.search(r"(\d+)\s*hrs?", label, flags=re.IGNORECASE)
    if mh:
        hrs = int(mh.group(1))
    mm = re.search(r"(\d+)\s*mins?", label, flags=re.IGNORECASE)
    if mm:
        mins = int(mm.group(1))
    total = hrs * 60 + mins
    return label, total if total > 0 else None


def _extract_best_seller(text: str | None) -> tuple[bool, Optional[str]]:
    """Detect 'Best seller' style badges across platforms.
    Returns (is_best_seller, label) where label could be 'Best seller', '#1 Best Seller', 'Bestseller', or "Amazon's Choice".
    """
    if not text:
        return False, None
    t = str(text)
    patterns = [
        r"#?\s*1\s*Best\s*Seller",
        r"Best\s*seller",
        r"Bestseller",
        r"Amazon'?s\s+Choice",
    ]
    for pat in patterns:
        m = re.search(pat, t, flags=re.IGNORECASE)
        if m:
            label = m.group(0)
            return True, label
    return False, None


def _normalize_discount(text: str | None) -> str | None:
    if not text:
        return None
    try:
        # Look for percentage first like "24% off"
        pct = re.search(r"(\d{1,3})%\s*off", text, flags=re.IGNORECASE)
        if pct:
            return f"{pct.group(1)}%"
        # Look for currency discount like "₹400 off"
        amt = re.search(r"₹\s*([\d,]+).*off", text, flags=re.IGNORECASE)
        if amt:
            return f"₹{amt.group(1).replace(',', '')}"
    except Exception:
        pass
    return None


def _discount_to_percent(discount: Optional[str]) -> Optional[float]:
    if not discount:
        return None
    try:
        match = re.search(r"(\d+(?:\.\d+)?)\s*%", str(discount))
        if match:
            return float(match.group(1))
    except Exception:
        return None
    return None


def _find_discount_from_texts(*texts: str) -> Tuple[Optional[str], Optional[float]]:
    for text in texts:
        if not text:
            continue
        label = _normalize_discount(text)
        if label:
            return label, _discount_to_percent(label)
    return None, None


def _normalize_count_token(token: str | None) -> Optional[int]:
    if not token:
        return None
    cleaned = str(token).strip().upper()
    cleaned = cleaned.replace(',', '').replace('~', '').replace(' ', '')
    if not cleaned:
        return None
    has_plus = cleaned.endswith('+')
    if has_plus:
        cleaned = cleaned[:-1]
    multiplier = 1.0
    if cleaned.endswith('K'):
        multiplier = 1_000
        cleaned = cleaned[:-1]
    elif cleaned.endswith('M'):
        multiplier = 1_000_000
        cleaned = cleaned[:-1]
    try:
        value = float(cleaned)
    except Exception:
        return None
    try:
        normalized = int(value * multiplier)
        return normalized if normalized >= 0 else None
    except Exception:
        return None


def _extract_recent_purchases(text: str | None) -> Optional[int]:
    if not text:
        return None
    patterns = [
        r"([\d,.]+\s*[kKmM]?\+?)\s+(?:people\s+)?bought",
        r"([\d,.]+\s*[kKmM]?\+?)\s+(?:orders|sold)",
        r"bought\s+([\d,.]+\s*[kKmM]?\+?)\s+times",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            count = _normalize_count_token(match.group(1))
            if count:
                return count
    return None


def _extract_delivery_days(text: str | None) -> Optional[int]:
    if not text:
        return None
    lowered = str(text).lower()
    lowered = lowered.replace('-', ' ')
    now = datetime.now()

    if "same day" in lowered or "today" in lowered:
        return 0
    if "day after tomorrow" in lowered:
        return 2
    if "tomorrow" in lowered:
        return 1

    direct_patterns = [
        r"(?:within|in)\s+(\d+)\s+day",
        r"(\d+)\s+day(?:s)?\s+(?:delivery|deliver|arrive|get it)",
        r"delivery\s+in\s+(\d+)\s+day",
        r"arrives?\s+in\s+(\d+)\s+day",
    ]
    for pattern in direct_patterns:
        match = re.search(pattern, lowered)
        if match:
            try:
                return int(match.group(1))
            except Exception:
                continue

    for day_name, target_idx in _DAY_NAME_TO_INDEX.items():
        if f"by {day_name}" in lowered or f"on {day_name}" in lowered:
            diff = (target_idx - now.weekday()) % 7
            return diff

    # Patterns with explicit dates like "by 12 march" or "by march 12"
    match = re.search(r"by\s+(\d{1,2})\s+([a-zA-Z]+)", lowered)
    if match:
        day = int(match.group(1))
        month_name = match.group(2).strip('.').lower()
        month = _MONTH_NAME_TO_INDEX.get(month_name)
        if month:
            year = now.year
            try:
                candidate = datetime(year, month, day)
            except ValueError:
                candidate = None
            if candidate and candidate < now:
                try:
                    candidate = datetime(year + 1, month, day)
                except ValueError:
                    candidate = None
            if candidate:
                delta = candidate - now
                if delta.days >= 0:
                    return delta.days

    match = re.search(r"by\s+([a-zA-Z]+)\s+(\d{1,2})", lowered)
    if match:
        month_name = match.group(1).strip('.').lower()
        day = int(match.group(2))
        month = _MONTH_NAME_TO_INDEX.get(month_name)
        if month:
            year = now.year
            try:
                candidate = datetime(year, month, day)
            except ValueError:
                candidate = None
            if candidate and candidate < now:
                try:
                    candidate = datetime(year + 1, month, day)
                except ValueError:
                    candidate = None
            if candidate:
                delta = candidate - now
                if delta.days >= 0:
                    return delta.days

    return None


def _prepare_offer_fields(offer: dict) -> dict:
    prepared = dict(offer)
    platform = prepared.get("platform") or prepared.get("vendor")
    if platform:
        prepared["platform"] = str(platform).strip()
    if prepared.get("vendor") is None and prepared.get("platform"):
        prepared["vendor"] = prepared["platform"]

    price_val = _normalize_number(prepared.get("price"))
    prepared["price_value"] = price_val

    discount_percent = prepared.get("discount_percent")
    if isinstance(discount_percent, str):
        discount_percent = _discount_to_percent(discount_percent)
    if discount_percent is None:
        discount_percent = _discount_to_percent(prepared.get("discount"))
    prepared["discount_percent"] = discount_percent

    delivery_days = prepared.get("delivery_days")
    if delivery_days is not None and not isinstance(delivery_days, (int, float)):
        delivery_days = _extract_delivery_days(str(delivery_days))
    if delivery_days is not None:
        try:
            delivery_days = int(delivery_days)
        except Exception:
            delivery_days = None
    prepared["delivery_days"] = delivery_days

    purchase_count = prepared.get("purchase_count")
    if purchase_count is not None and not isinstance(purchase_count, (int, float)):
        purchase_count = _normalize_count_token(str(purchase_count))
    if isinstance(purchase_count, float):
        purchase_count = int(purchase_count)
    prepared["purchase_count"] = purchase_count

    review_count = prepared.get("review_count")
    if review_count is not None and not isinstance(review_count, int):
        try:
            prepared["review_count"] = int(float(str(review_count).replace(',', '')))
        except Exception:
            prepared["review_count"] = None

    rating = prepared.get("rating")
    if rating is not None and not isinstance(rating, (int, float)):
        try:
            rating = float(str(rating))
        except Exception:
            rating = None
        prepared["rating"] = rating

    # Normalize best_seller to boolean if present
    if prepared.get("best_seller") is not None:
        prepared["best_seller"] = bool(prepared.get("best_seller"))
    else:
        prepared["best_seller"] = False

    return prepared


def _offer_matches_filters(
    offer: dict,
    min_price: Optional[float],
    max_price: Optional[float],
    min_discount_percent: Optional[float],
    max_delivery_days: Optional[int],
    min_purchase_count: Optional[int],
    platform_filters: Optional[set],
    min_rating: Optional[float] = None,
    min_review_count: Optional[int] = None,
    require_best_seller: Optional[bool] = None,
    require_image: Optional[bool] = None,
) -> bool:
    platform = (offer.get("platform") or offer.get("vendor") or "").lower()
    if platform_filters and platform not in platform_filters:
        return False

    price_val = offer.get("price_value")
    if min_price is not None:
        if price_val is None or price_val < min_price:
            return False
    if max_price is not None:
        if price_val is None or price_val > max_price:
            return False

    discount_percent = offer.get("discount_percent")
    if min_discount_percent is not None:
        if discount_percent is None or discount_percent < min_discount_percent:
            return False

    delivery_days = offer.get("delivery_days")
    if max_delivery_days is not None:
        if delivery_days is None or delivery_days > max_delivery_days:
            return False

    purchase_count = offer.get("purchase_count")
    if min_purchase_count is not None:
        if purchase_count is None or purchase_count < min_purchase_count:
            return False

    # Rating and reviews
    if min_rating is not None:
        r = offer.get("rating")
        if r is None or r < float(min_rating):
            return False
    if min_review_count is not None:
        rc = offer.get("review_count")
        try:
            rc_int = int(rc) if rc is not None else None
        except Exception:
            rc_int = None
        if rc_int is None or rc_int < int(min_review_count):
            return False
    # Best seller badge
    if require_best_seller:
        if not bool(offer.get("best_seller")):
            return False
    # Image requirement
    if require_image:
        img = offer.get("image")
        if not img or not str(img).strip():
            return False
    return True


def filter_offers(
    offers: Sequence[dict],
    min_price: Optional[float],
    max_price: Optional[float],
    min_discount_percent: Optional[float],
    max_delivery_days: Optional[int],
    min_purchase_count: Optional[int],
    platform_filters: Optional[set],
    *,
    min_rating: Optional[float] = None,
    min_review_count: Optional[int] = None,
    require_best_seller: Optional[bool] = None,
    require_image: Optional[bool] = None,
) -> list:
    filtered = []
    for offer in offers:
        prepared = _prepare_offer_fields(offer)
        if _offer_matches_filters(
            prepared,
            min_price,
            max_price,
            min_discount_percent,
            max_delivery_days,
            min_purchase_count,
            platform_filters,
            min_rating=min_rating,
            min_review_count=min_review_count,
            require_best_seller=require_best_seller,
            require_image=require_image,
        ):
            cleaned = dict(prepared)
            cleaned.pop("price_value", None)
            filtered.append(cleaned)
    return filtered

def scrape_amazon(product_name):
    headers = {"User-Agent": "Mozilla/5.0"}
    search_url = f"https://www.amazon.in/s?k={product_name.replace(' ', '+')}"
    offers = []
    # 1) Fast path: static HTML parsing first
    try:
        html = _fetch_html(search_url, timeout=8)
        if html:
            soup = BeautifulSoup(html, 'html.parser')
            cards = soup.select("div.s-main-slot div[data-component-type='s-search-result']")
            for c in cards[:50]:  # increased scan limit for more offers
                try:
                    # Title
                    t = c.select_one('h2 a span')
                    name = (t.get_text().strip() if t else None)
                    # Price
                    p = c.select_one('span.a-price span.a-offscreen, span.a-price-whole')
                    price_text = None
                    if p and p.get_text():
                        m = re.search(r"([\d,]+(?:\.\d+)?)", p.get_text())
                        if m:
                            price_text = m.group(1).replace(',', '')
                    if not price_text:
                        m = re.search(r"₹\s*([\d,]+)", c.get_text())
                        if m:
                            price_text = m.group(1).replace(',', '')
                    # Link
                    a = c.select_one('h2 a')
                    href = a.get('href') if a else None
                    if href and not href.startswith('http'):
                        href = _absolutize(href, 'https://www.amazon.in')
                    # Image
                    img_url = _get_image_from_container(c, a, origin='https://www.amazon.in')
                    # Rating & reviews
                    rating = None
                    rr = None
                    alt = c.select_one('span.a-icon-alt')
                    if alt and alt.get_text():
                        mm = re.search(r"(\d+(?:\.\d+)?)", alt.get_text())
                        if mm:
                            try:
                                rating = float(mm.group(1))
                            except Exception:
                                rating = None
                    rr_el = c.select_one('span[aria-label$="ratings" i], span[aria-label$="rating" i]')
                    if rr_el and rr_el.get('aria-label'):
                        try:
                            rr = int(rr_el.get('aria-label').split()[0].replace(',', ''))
                        except Exception:
                            rr = None
                    discount_label, discount_percent = _find_discount_from_texts(c.get_text())
                    expected_by_iso, expected_days = _extract_expected_delivery(c.get_text())
                    delivery_days = _extract_delivery_days(c.get_text())
                    if delivery_days is None and expected_days is not None:
                        delivery_days = expected_days
                    is_best, best_label = _extract_best_seller(c.get_text())
                    purchase_count = _extract_recent_purchases(c.get_text())
                    if name and name.lower().startswith('add to compare'):
                        continue
                    if name and price_text and href:
                        offers.append({
                            'vendor': 'Amazon',
                            'platform': 'Amazon',
                            'name': name,
                            'price': price_text,
                            'link': href,
                            'image': img_url,
                            'rating': rating if rating is not None else 0,
                            'review_count': rr if rr is not None else 0,
                            'discount': discount_label,
                            'discount_percent': discount_percent,
                            'delivery_days': delivery_days,
                            'purchase_count': purchase_count,
                            'expected_by': expected_by_iso,
                            'best_seller': bool(is_best),
                            'best_tag': best_label,
                        })
                        if len(offers) >= 12:
                            break
                except Exception:
                    continue
            if offers:
                return offers
    except Exception:
        pass

    # 2) Fallback: Selenium (guarded to avoid driver issues)
    if os.environ.get('ECOM_DISABLE_SELENIUM', '0').strip() == '1':
        return offers
    try:
        from selenium.webdriver.common.by import By
        driver = _new_driver(headless=True)
        try:
            driver.get(search_url)
            _try_accept_cookies(driver)
            time.sleep(3)
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)
            cards = driver.find_elements(By.XPATH, "//div[@data-component-type='s-search-result']")
            for card in cards[:20]:  # raise selenium scan limit
                try:
                    txt = card.text
                    lines = txt.splitlines()
                    name = lines[0] if lines else None
                    price = None
                    for line in lines:
                        m = re.search(r"₹([\d,]+)", line)
                        if m:
                            price = m.group(1).replace(',', '')
                            break
                    rating = None
                    try:
                        alt = card.find_element(By.CSS_SELECTOR, 'span.a-icon-alt')
                        mm = re.search(r"(\d+(?:\.\d+)?)", alt.text)
                        if mm:
                            rating = float(mm.group(1))
                    except Exception:
                        pass
                    review_count = None
                    # Get link
                    href = None
                    for le in card.find_elements(By.TAG_NAME, 'a'):
                        link = le.get_attribute('href')
                        if link and ('/dp/' in link or '/gp/' in link):
                            href = link
                            break
                    # Image
                    img_url = None
                    try:
                        ie = card.find_element(By.CSS_SELECTOR, 'img.s-image')
                        img_url = ie.get_attribute('src') or ie.get_attribute('data-src')
                    except Exception:
                        pass
                    discount_label, discount_percent = _find_discount_from_texts(txt)
                    expected_by_iso, expected_days = _extract_expected_delivery(txt)
                    delivery_days = _extract_delivery_days(txt) or expected_days
                    is_best, best_label = _extract_best_seller(txt)
                    purchase_count = _extract_recent_purchases(txt)
                    if name and name.lower().startswith('add to compare'):
                        continue
                    if name and price and href:
                        offers.append({
                            'vendor': 'Amazon',
                            'platform': 'Amazon',
                            'name': name.strip(),
                            'price': price,
                            'link': href,
                            'image': img_url,
                            'rating': rating,
                            'review_count': review_count,
                            'discount': discount_label,
                            'discount_percent': discount_percent,
                            'delivery_days': delivery_days,
                            'purchase_count': purchase_count,
                            'expected_by': expected_by_iso,
                            'best_seller': bool(is_best),
                            'best_tag': best_label,
                        })
                        if len(offers) >= 10:
                            break
                except Exception:
                    continue
        finally:
            try:
                driver.quit()
            except Exception:
                pass
    except Exception as e:
        print(f"Amazon Selenium scraping error: {e}")
    return offers

def scrape_flipkart(product_name):
    headers = {"User-Agent": "Mozilla/5.0"}
    search_url = f"https://www.flipkart.com/search?q={product_name.replace(' ', '+')}"
    offers = []
    # 1) Fast path: static HTML when possible
    try:
        html = _fetch_html(search_url, timeout=8)
        if html:
            soup = BeautifulSoup(html, "html.parser")
            anchors = soup.select("a._1fQZEK, a.s1Q9rs, a.IRpwTa, a[href*='/p/']")
            seen = set()
            for a in anchors[:80]:  # increased scan limit
                try:
                    href = a.get("href")
                    if not href:
                        continue
                    if not href.startswith("http"):
                        href = _absolutize(href, "https://www.flipkart.com")
                    if href in seen:
                        continue
                    seen.add(href)
                    # Container context
                    container = a
                    parent = a
                    for _ in range(6):
                        parent = getattr(parent, 'parent', None)
                        if not parent:
                            break
                        classes = parent.get('class', []) if hasattr(parent, 'get') else []
                        if any(c in ('_2kHMtA','_4ddWXP','_1AtVbE','_13oc-S','_3pLy-c') for c in classes):
                            container = parent
                            break
                    # Title
                    title_text = None
                    if 's1Q9rs' in (a.get('class') or []):
                        title_text = (a.get_text() or '').strip()
                    elif 'IRpwTa' in (a.get('class') or []):
                        title_text = (a.get_text() or '').strip()
                    if not title_text:
                        t = a.select_one('div._4rR01T')
                        title_text = (t.get_text().strip() if t else None)
                    if not title_text:
                        t = container.select_one('div._4rR01T')
                        title_text = (t.get_text().strip() if t else None)
                    if not title_text:
                        # fallback: first non-price, non-discount line
                        lines = (container.get_text("\n") or '').splitlines()
                        title_text = next((ln.strip() for ln in lines if ln.strip() and '₹' not in ln and '%' not in ln and 'off' not in ln.lower()), None)
                    # Price
                    price_text = None
                    p = container.select_one('div._30jeq3')
                    if p and p.get_text():
                        m = re.search(r"([\d,]+(?:\.\d+)?)", p.get_text())
                        if m:
                            price_text = m.group(1).replace(',', '')
                    if not price_text:
                        m = re.search(r"₹\s*([\d,]+)", container.get_text())
                        if m:
                            price_text = m.group(1).replace(',', '')
                    # Image
                    img_url = _get_image_from_container(container, a, origin="https://www.flipkart.com")
                    # Rating & reviews
                    rating = None
                    review_count = None
                    rr = container.select_one('span._2_R_DZ, span[class*="_2_R_DZ"]')
                    if rr and rr.get_text():
                        m = re.search(r"([\d,]+)\s+Ratings.*?([\d,]+)\s+Reviews", rr.get_text())
                        if m:
                            review_count = int(m.group(2).replace(',', ''))
                        else:
                            nums = re.findall(r"([\d,]+)", rr.get_text())
                            if nums:
                                review_count = int(nums[-1].replace(',', ''))
                    if review_count is None:
                        # very loose fallback on entire container text
                        txt = container.get_text(" ")
                        m = re.search(r"([\d,.]+)\s+Reviews", txt, flags=re.I)
                        if m:
                            review_count = int(float(m.group(1).replace(',', '')))
                    r_el = container.select_one('div._3LWZlK, span._3LWZlK')
                    if r_el and r_el.get_text():
                        try:
                            rating = float(r_el.get_text().strip())
                        except Exception:
                            rating = None
                    if rating is None:
                        rating = _extract_rating_from_aria(container)
                    # Skip noise anchors like 'Add to Compare'
                    if title_text and 'add to compare' in title_text.lower():
                        title_text = None
                    if title_text and 'add to compare' in title_text.lower():
                        continue
                    if title_text and price_text and href:
                        text_block = container.get_text(" ") if container else a.get_text(" ")
                        disc_el = container.select_one('div._3Ay6Sb span, div._3Ay6Sb') if container else None
                        disc_text = disc_el.get_text(strip=True) if disc_el else None
                        discount_label, discount_percent = _find_discount_from_texts(
                            disc_text,
                            text_block,
                        )
                        expected_by_iso, expected_days = _extract_expected_delivery(text_block)
                        delivery_days = _extract_delivery_days(text_block)
                        if delivery_days is None and expected_days is not None:
                            delivery_days = expected_days
                        is_best, best_label = _extract_best_seller(text_block)
                        purchase_count = _extract_recent_purchases(text_block)
                        offers.append({
                            "vendor": "Flipkart",
                            "platform": "Flipkart",
                            "name": title_text,
                            "price": price_text,
                            "link": href,
                            "image": img_url,
                            "rating": rating if rating is not None else 0,
                            "review_count": review_count if review_count is not None else 0,
                            "discount": discount_label,
                            "discount_percent": discount_percent,
                            "delivery_days": delivery_days,
                            "expected_by": expected_by_iso,
                            "purchase_count": purchase_count,
                            "best_seller": bool(is_best),
                            "best_tag": best_label,
                        })
                        if len(offers) >= 15:
                            break
                except Exception:
                    continue
            if offers:
                return offers
    except Exception:
        # Fall back to Selenium path
        pass

    # 2) Selenium fallback
    try:
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        driver = _new_driver(headless=True)
        try:
            driver.get(search_url)
            _try_accept_cookies(driver)
            driver.implicitly_wait(3)
        # Close login modal if present
            try:
                WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "a._1fQZEK, a.s1Q9rs, a.IRpwTa, a[href*='/p/']"))
                )
            except Exception:
                pass
            for sel in ["button._2KpZ6l._2doB4z", "button[aria-label='Close']"]:
                try:
                    btn = driver.find_element(By.CSS_SELECTOR, sel)
                    if btn.is_displayed():
                        btn.click()
                        time.sleep(0.5)
                except Exception:
                    continue
            # Try primary product anchors (desktop list view) and common grid variants
            anchors = driver.find_elements(By.CSS_SELECTOR, "a._1fQZEK, a.s1Q9rs, a.IRpwTa, a[href*='/p/']")
            # Scroll to load more if very few; retry a couple of times
            if len(anchors) < 3:
                for _ in range(2):
                    try:
                        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                        time.sleep(0.8)
                    except Exception:
                        pass
                    anchors = driver.find_elements(By.CSS_SELECTOR, "a._1fQZEK, a.s1Q9rs, a.IRpwTa, a[href*='/p/']")
                    if len(anchors) >= 3:
                        break
            print(f"Flipkart Selenium product cards found: {len(anchors)}")
            start_time = time.time()
            # Iterate more anchors but cap collected offers for speed
            for a in anchors[:50]:  # raise selenium limit
                try:
                    href = a.get_attribute("href")
                    # Find nearest container for title/price
                    container = a
                    # Try common Flipkart card wrappers
                    for xp in [
                        "ancestor::div[contains(@class, '_2kHMtA')]",
                        "ancestor::div[contains(@class, '_4ddWXP')]",
                        "ancestor::div[contains(@class, '_1AtVbE')]",
                    ]:
                        try:
                            container = a.find_element(By.XPATH, xp)
                            break
                        except Exception:
                            continue
                    # Title candidates
                    title_text = None
                    try:
                        a_classes = (a.get_attribute('class') or '').split()
                        if 's1Q9rs' in a_classes or 'IRpwTa' in a_classes:
                            title_text = a.text.strip()
                    except Exception:
                        pass
                    if not title_text:
                        for sel in [
                            ".//div[contains(@class, '_4rR01T')]",
                            ".//div[contains(@class, '_2WkVRV')]",
                            ".//img[@alt]",
                        ]:
                            try:
                                el = container.find_element(By.XPATH, sel)
                                title_text = el.get_attribute('alt') if el.tag_name.lower() == 'img' else el.text
                                if title_text:
                                    break
                            except Exception:
                                continue
                    if not title_text:
                        # Fallback: first line that isn't price/discount
                        try:
                            lines = container.text.splitlines()
                            title_text = next((ln for ln in lines if len(ln.strip()) > 6 and '₹' not in ln and '%' not in ln and 'off' not in ln.lower()), None)
                        except Exception:
                            title_text = None
                    if not title_text:
                        # Final fallback: anchor text/title
                        try:
                            title_text = a.get_attribute('title') or a.text
                        except Exception:
                            title_text = None
                    # Price
                    price_text = None
                    try:
                        price_el = container.find_element(By.XPATH, ".//div[contains(@class, '_30jeq3')]")
                        # Extract digits only (no ₹)
                        m = re.search(r"([\d,]+(?:\.\d+)?)", price_el.text)
                        if m:
                            price_text = m.group(1).replace(',', '')
                    except Exception:
                        # Fallback: first ₹ amount in the container text
                        try:
                            txt = container.text
                            m = re.search(r"₹\s*([\d,]+)", txt)
                            if m:
                                price_text = m.group(1).replace(',', '')
                        except Exception:
                            pass
                    # Image (try common img under container)
                    img_url = None
                    try:
                        img_elem = container.find_element(By.CSS_SELECTOR, "img")
                        img_url = (
                            img_elem.get_attribute("src")
                            or img_elem.get_attribute("data-src")
                            or img_elem.get_attribute("srcset")
                            or img_elem.get_attribute("data-srcset")
                        )
                        if img_url and ' ' in img_url:
                            img_url = img_url.split(' ')[0]
                    except Exception:
                        img_url = None
                    # Rating & reviews
                    rating = None
                    review_count = None
                    try:
                        r_el = container.find_element(By.CSS_SELECTOR, 'div._3LWZlK')
                        if r_el and r_el.text:
                            try:
                                rating = float(r_el.text)
                            except Exception:
                                rating = None
                    except Exception:
                        pass
                    try:
                        rr_el = container.find_element(By.CSS_SELECTOR, 'span._2_R_DZ')
                        if rr_el and rr_el.text:
                            import re as _re
                            # pattern like "123 Ratings & 45 Reviews"
                            m = _re.search(r"([\d,]+)\s+Ratings.*?([\d,]+)\s+Reviews", rr_el.text)
                            if m:
                                review_count = int(m.group(2).replace(',', ''))
                            else:
                                nums = _re.findall(r"([\d,]+)", rr_el.text)
                                if nums:
                                    review_count = int(nums[-1].replace(',', ''))
                    except Exception:
                        # Fallback: parse from container text
                        try:
                            m = re.search(r"([\d,]+)\s+Ratings.*?([\d,]+)\s+Reviews", container.text)
                            if m:
                                review_count = int(m.group(2).replace(',', ''))
                        except Exception:
                            pass
                    if not (title_text and price_text and href):
                        continue
                    container_text = container.text if container else a.text
                    disc_text = None
                    try:
                        disc_el = container.find_element(By.CSS_SELECTOR, 'div._3Ay6Sb')
                        if disc_el.text:
                            disc_text = disc_el.text
                    except Exception:
                        pass
                    discount_label, discount_percent = _find_discount_from_texts(
                        disc_text,
                        container_text,
                    )
                    expected_by_iso, expected_days = _extract_expected_delivery(container_text)
                    delivery_days = _extract_delivery_days(container_text) or expected_days
                    is_best, best_label = _extract_best_seller(container_text)
                    purchase_count = _extract_recent_purchases(container_text)
                    if title_text and 'add to compare' in title_text.lower():
                        continue
                    offer = {
                        "vendor": "Flipkart",
                        "platform": "Flipkart",
                        "name": title_text.strip(),
                        "price": price_text,
                        "link": href,
                        "image": img_url,
                        "rating": rating,
                        "review_count": review_count,
                        "discount": discount_label,
                        "discount_percent": discount_percent,
                        "delivery_days": delivery_days,
                        "expected_by": expected_by_iso,
                        "purchase_count": purchase_count,
                        "best_seller": bool(is_best),
                        "best_tag": best_label,
                    }
                    offers.append(offer)
                    if len(offers) >= 12:
                        break
                    # Time budget safety: ~10s per site max
                    if time.time() - start_time > 10:
                        break
                except Exception as e:
                    continue
        finally:
            try:
                driver.quit()
            except Exception:
                pass
    except Exception as e:
        print(f"Flipkart Selenium scraping error: {e}")
    return offers

def scrape_croma(product_name):
    headers = {"User-Agent": "Mozilla/5.0"}
    search_url = f"https://www.croma.com/search/?text={product_name.replace(' ', '+')}"
    offers = []
    try:
        # Try static first with better headers to avoid instant block
        headers_hard = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-IN,en;q=0.9",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
        }
        resp = requests.get(search_url, timeout=12, headers=headers_hard)
        print(f"Croma HTML length: {len(resp.text)}")
        soup = BeautifulSoup(resp.text, "html.parser")
        product_card = soup.find("li", {"class": "product-item"})
        print(f"Croma product card found: {product_card is not None}")
        if product_card:
            title_elem = product_card.find("h3", {"class": "product-title"})
            price_elem = product_card.find("span", {"class": "amount"})
            link_elem = product_card.find("a", {"class": "product-item-link"})
            # Image
            img_url = None
            try:
                img_elem = product_card.find("img")
                if img_elem:
                    img_url = img_elem.get("data-src") or img_elem.get("src")
            except Exception:
                img_url = None
            if title_elem and price_elem and link_elem:
                # Try to extract rating and review count
                rating = None
                review_count = None
                rating_elem = product_card.find("div", {"class": "product-rating"})
                if rating_elem and rating_elem.text:
                    m = re.search(r"([\d.]+)", rating_elem.text)
                    if m:
                        try:
                            rating = float(m.group(1))
                        except Exception:
                            rating = None
                review_elem = product_card.find("span", {"class": "review-count"})
                if review_elem and review_elem.text:
                    m = re.search(r"([\d,]+)", review_elem.text)
                    if m:
                        try:
                            review_count = int(m.group(1).replace(",", ""))
                        except Exception:
                            review_count = None
                offer = {
                    "vendor": "Croma",
                    "name": title_elem.text.strip(),
                    "price": price_elem.text.strip().replace(",", ""),
                    "link": link_elem.get("href"),
                    "image": img_url,
                    "rating": rating if rating is not None else 0,
                    "review_count": review_count if review_count is not None else 0,
                }
                offers.append(offer)
        # Selenium fallback if static HTML returned nothing
        if not offers:
            try:
                from selenium.webdriver.common.by import By
                from selenium.webdriver.support.ui import WebDriverWait
                from selenium.webdriver.support import expected_conditions as EC
                driver = _new_driver(headless=True)
                driver.get(search_url)
                _try_accept_cookies(driver)
                WebDriverWait(driver, 10).until(
                    EC.any_of(
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'li.product-item')),
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'a.product-item-link')),
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'a[href*="/p/"]')),
                    )
                )
                items = driver.find_elements(By.CSS_SELECTOR, 'li.product-item')
                if not items:
                    items = driver.find_elements(By.CSS_SELECTOR, 'a.product-item-link')
                if not items:
                    items = driver.find_elements(By.CSS_SELECTOR, 'a[href*="/p/"]')
                for card in items[:5]:
                    try:
                        title = None
                        price = None
                        link = None
                        image = None
                        try:
                            try:
                                title_el = card.find_element(By.CSS_SELECTOR, 'h3.product-title')
                                title = title_el.text.strip()
                            except Exception:
                                if card.tag_name.lower() == 'a':
                                    title = card.get_attribute('title') or card.text
                        except Exception:
                            pass
                        try:
                            price_el = card.find_element(By.CSS_SELECTOR, 'span.amount')
                            price = price_el.text.strip().replace(',', '')
                        except Exception:
                            # Fallback regex on card text
                            try:
                                m = re.search(r"₹\s*([\d,]+)", card.text)
                                if m:
                                    price = m.group(0).replace(',', '')
                            except Exception:
                                pass
                        try:
                            if card.tag_name.lower() == 'a':
                                link = card.get_attribute('href')
                            else:
                                a_el = card.find_element(By.CSS_SELECTOR, 'a.product-item-link')
                                link = a_el.get_attribute('href')
                        except Exception:
                            pass
                        try:
                            img_el = card.find_element(By.CSS_SELECTOR, 'img')
                            image = img_el.get_attribute('data-src') or img_el.get_attribute('src')
                        except Exception:
                            pass
                        if title and price and link:
                            offers.append({
                                'vendor': 'Croma',
                                'name': title,
                                'price': price,
                                'link': link,
                                'image': image,
                                'rating': None,
                                'review_count': None,
                            })
                    except Exception:
                        continue
                driver.quit()
            except Exception as _e:
                print(f"Croma Selenium fallback error: {_e}")
    except Exception as e:
        print(f"Croma scraping error: {e}")
    return offers

def scrape_reliance(product_name):
    headers = {"User-Agent": "Mozilla/5.0"}
    search_url = f"https://www.reliancedigital.in/search?q={product_name.replace(' ', '+')}"
    offers = []
    try:
        headers_hard = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-IN,en;q=0.9",
        }
        resp = requests.get(search_url, timeout=12, headers=headers_hard)
        print(f"Reliance HTML length: {len(resp.text)}")
        soup = BeautifulSoup(resp.text, "html.parser")
        product_card = soup.find("div", {"class": "sp__product-box"})
        print(f"Reliance product card found: {product_card is not None}")
        if product_card:
            title_elem = product_card.find("a", {"class": "sp__product-title"})
            price_elem = product_card.find("span", {"class": "TextWeb__Text-sc-1cyx778-0 gkCjZv"})
            link_elem = product_card.find("a", {"class": "sp__product-title"})
            # Image
            img_url = None
            try:
                img_elem = product_card.find("img")
                if img_elem:
                    img_url = img_elem.get("data-src") or img_elem.get("src")
            except Exception:
                img_url = None
            if title_elem and price_elem and link_elem:
                # Try to extract rating and review count
                rating = None
                review_count = None
                rating_elem = product_card.find("span", {"class": "product-rating"})
                if rating_elem and rating_elem.text:
                    m = re.search(r"([\d.]+)", rating_elem.text)
                    if m:
                        try:
                            rating = float(m.group(1))
                        except Exception:
                            rating = None
                review_elem = product_card.find("span", {"class": "review-count"})
                if review_elem and review_elem.text:
                    m = re.search(r"([\d,]+)", review_elem.text)
                    if m:
                        try:
                            review_count = int(m.group(1).replace(",", ""))
                        except Exception:
                            review_count = None
                offer = {
                    "vendor": "Reliance Digital",
                    "name": title_elem.text.strip(),
                    "price": price_elem.text.strip().replace(",", ""),
                    "link": "https://www.reliancedigital.in" + link_elem.get("href"),
                    "image": img_url,
                    "rating": rating if rating is not None else 0,
                    "review_count": review_count if review_count is not None else 0,
                }
                offers.append(offer)
        # Selenium fallback if static HTML returned nothing
        if not offers:
            try:
                from selenium.webdriver.common.by import By
                from selenium.webdriver.support.ui import WebDriverWait
                from selenium.webdriver.support import expected_conditions as EC
                driver = _new_driver(headless=True)
                driver.get(search_url)
                _try_accept_cookies(driver)
                WebDriverWait(driver, 12).until(
                    EC.any_of(
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'div.sp__product-box')),
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'a.sp__product-title')),
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'a[href*="/p/"]')),
                    )
                )
                items = driver.find_elements(By.CSS_SELECTOR, 'div.sp__product-box')
                if not items:
                    items = driver.find_elements(By.CSS_SELECTOR, 'a.sp__product-title, a[href*="/p/"]')
                for card in items[:5]:
                    try:
                        title = None
                        link = None
                        price = None
                        image = None
                        try:
                            if card.tag_name.lower() == 'a':
                                a = card
                            else:
                                a = card.find_element(By.CSS_SELECTOR, 'a.sp__product-title')
                            title = (a.text or a.get_attribute('title') or '').strip()
                            link = a.get_attribute('href')
                            if link and link.startswith('/'):
                                link = 'https://www.reliancedigital.in' + link
                        except Exception:
                            pass
                        # Price from span or fallback regex
                        try:
                            spans = card.find_elements(By.CSS_SELECTOR, 'span')
                            for s in spans:
                                t = s.text.strip()
                                if '₹' in t:
                                    price = t.replace(',', '')
                                    break
                            if not price:
                                m = re.search(r"₹\s*([\d,]+)", card.text)
                                if m:
                                    price = m.group(0).replace(',', '')
                        except Exception:
                            pass
                        try:
                            img_el = card.find_element(By.CSS_SELECTOR, 'img')
                            image = img_el.get_attribute('data-src') or img_el.get_attribute('src')
                        except Exception:
                            pass
                        if title and link and price:
                            offers.append({
                                'vendor': 'Reliance Digital',
                                'name': title,
                                'price': price,
                                'link': link,
                                'image': image,
                                'rating': None,
                                'review_count': None,
                            })
                    except Exception:
                        continue
                driver.quit()
            except Exception as _e:
                print(f"Reliance Selenium fallback error: {_e}")
    except Exception as e:
        print(f"Reliance Digital scraping error: {e}")
    return offers

def scrape_tatacliq(product_name):
    headers = {"User-Agent": "Mozilla/5.0"}
    search_url = f"https://www.tatacliq.com/search/?searchCategory=all&text={product_name.replace(' ', '+')}"
    offers = []
    try:
        headers_hard = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-IN,en;q=0.9",
        }
        resp = requests.get(search_url, timeout=12, headers=headers_hard)
        print(f"TataCliq HTML length: {len(resp.text)}")
        soup = BeautifulSoup(resp.text, "html.parser")
        product_card = soup.find("div", {"class": "ProductModule__productBox"})
        print(f"TataCliq product card found: {product_card is not None}")
        if product_card:
            title_elem = product_card.find("a", {"class": "ProductModule__productName"})
            price_elem = product_card.find("span", {"class": "ProductModule__price"})
            link_elem = product_card.find("a", {"class": "ProductModule__productName"})
            # Image
            img_url = None
            try:
                img_elem = product_card.find("img")
                if img_elem:
                    img_url = img_elem.get("data-src") or img_elem.get("src")
            except Exception:
                img_url = None
            if title_elem and price_elem and link_elem:
                # Try to extract rating and review count
                rating = None
                review_count = None
                rating_elem = product_card.find("span", {"class": "product-rating"})
                if rating_elem and rating_elem.text:
                    m = re.search(r"([\d.]+)", rating_elem.text)
                    if m:
                        try:
                            rating = float(m.group(1))
                        except Exception:
                            rating = None
                review_elem = product_card.find("span", {"class": "review-count"})
                if review_elem and review_elem.text:
                    m = re.search(r"([\d,]+)", review_elem.text)
                    if m:
                        try:
                            review_count = int(m.group(1).replace(",", ""))
                        except Exception:
                            review_count = None
                offer = {
                    "vendor": "TataCliq",
                    "name": title_elem.text.strip(),
                    "price": price_elem.text.strip().replace(",", ""),
                    "link": "https://www.tatacliq.com" + link_elem.get("href"),
                    "image": img_url,
                    "rating": rating if rating is not None else 0,
                    "review_count": review_count if review_count is not None else 0,
                }
                offers.append(offer)
        # Selenium fallback if static HTML returned nothing
        if not offers:
            try:
                from selenium.webdriver.common.by import By
                from selenium.webdriver.support.ui import WebDriverWait
                from selenium.webdriver.support import expected_conditions as EC
                driver = _new_driver(headless=True)
                driver.get(search_url)
                _try_accept_cookies(driver)
                WebDriverWait(driver, 12).until(
                    EC.any_of(
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'div.ProductModule__productBox')),
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'a.ProductModule__productName')),
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'a[href*="/product/"]')),
                    )
                )
                items = driver.find_elements(By.CSS_SELECTOR, 'div.ProductModule__productBox')
                if not items:
                    items = driver.find_elements(By.CSS_SELECTOR, 'a.ProductModule__productName, a[href*="/product/"]')
                for card in items[:5]:
                    try:
                        title = None
                        link = None
                        price = None
                        image = None
                        try:
                            if card.tag_name.lower() == 'a':
                                a = card
                            else:
                                a = card.find_element(By.CSS_SELECTOR, 'a.ProductModule__productName')
                            title = (a.text or a.get_attribute('title') or '').strip()
                            link = a.get_attribute('href')
                            if link and link.startswith('/'):
                                link = 'https://www.tatacliq.com' + link
                        except Exception:
                            pass
                        try:
                            price_el = card.find_element(By.CSS_SELECTOR, 'span.ProductModule__price')
                            price = price_el.text.strip().replace(',', '')
                        except Exception:
                            # Fallback: find any ₹ price
                            try:
                                spans = card.find_elements(By.CSS_SELECTOR, 'span, div')
                                for s in spans:
                                    t = s.text.strip()
                                    if '₹' in t:
                                        price = t.replace(',', '')
                                        break
                                if not price:
                                    m = re.search(r"₹\s*([\d,]+)", card.text)
                                    if m:
                                        price = m.group(0).replace(',', '')
                            except Exception:
                                pass
                        try:
                            img_el = card.find_element(By.CSS_SELECTOR, 'img')
                            image = img_el.get_attribute('data-src') or img_el.get_attribute('src')
                        except Exception:
                            pass
                        if title and link and price:
                            offers.append({
                                'vendor': 'TataCliq',
                                'name': title,
                                'price': price,
                                'link': link,
                                'image': image,
                                'rating': None,
                                'review_count': None,
                            })
                    except Exception:
                        continue
                driver.quit()
            except Exception as _e:
                print(f"TataCliq Selenium fallback error: {_e}")
    except Exception as e:
        print(f"TataCliq scraping error: {e}")
    return offers


def scrape_meesho(product_name):
    """Scrape Meesho search results using fast static JSON when available, otherwise Selenium."""
    search_url = f"https://www.meesho.com/search?q={product_name.replace(' ', '+')}"
    offers = []
    # 1) Fast path: static HTML -> __NEXT_DATA__ JSON
    try:
        html = _fetch_html(search_url, timeout=10)
        if html:
            try:
                # Look for Next.js payload
                soup = BeautifulSoup(html, "html.parser")
                next_data_el = soup.find("script", id="__NEXT_DATA__")
                if next_data_el and next_data_el.string:
                    data = json.loads(next_data_el.string)
                    # Walk JSON to find arrays of product-like dicts
                    for d in _iter_dicts(data):
                        # Heuristic: object with array named 'products' or similar
                        for key in list(d.keys()):
                            val = d.get(key)
                            if isinstance(val, list) and len(val) > 0 and isinstance(val[0], dict):
                                # Inspect a few items for name/price/url
                                for item in val[:20]:
                                    try:
                                        name = _first_non_empty(
                                            item.get("name"), item.get("title"), item.get("product_name"),
                                        )
                                        # Various price fields
                                        price_raw = _first_non_empty(
                                            item.get("price"), item.get("final_price"), item.get("selling_price"),
                                            (item.get("price") or {}).get("value") if isinstance(item.get("price"), dict) else None,
                                        )
                                        price_text = _normalize_price_any(price_raw)
                                        # Link candidates
                                        link = _first_non_empty(
                                            item.get("url"), item.get("seo_url"), item.get("slug"), item.get("productUrl")
                                        )
                                        img = _first_non_empty(
                                            item.get("image"), item.get("imageUrl"), item.get("image_url"), item.get("thumbnail"),
                                        )
                                        discount_label, discount_percent = _find_discount_from_texts(
                                            str(item.get("discount_text") or ""),
                                            str(item.get("discount") or ""),
                                            str(item.get("tagline") or ""),
                                        )
                                        delivery_source = _first_non_empty(
                                            item.get("delivery_text"),
                                            item.get("delivery"),
                                            item.get("deliveryMessage"),
                                            item.get("deliverySummary"),
                                        )
                                        delivery_days = _extract_delivery_days(str(delivery_source) if delivery_source else None)
                                        purchase_count = None
                                        for key in (
                                            "purchase_count",
                                            "orders_count",
                                            "orders",
                                            "recent_orders",
                                            "sold_count",
                                            "ordersCount",
                                            "soldCount",
                                        ):
                                            if key in item:
                                                purchase_count = _normalize_count_token(item.get(key))
                                                if purchase_count:
                                                    break
                                        if not purchase_count:
                                            for highlight in item.get("highlights", []) or []:
                                                purchase_count = _extract_recent_purchases(str(highlight))
                                                if purchase_count:
                                                    break
                                        if not purchase_count:
                                            purchase_count = _extract_recent_purchases(
                                                str(item.get("description") or "")
                                            )
                                        if link and isinstance(link, str) and not link.startswith("http"):
                                            link = _absolutize(link, "https://www.meesho.com")
                                        if name and price_text and link:
                                            offers.append({
                                                "vendor": "Meesho",
                                                "platform": "Meesho",
                                                "name": str(name).strip(),
                                                "price": price_text,
                                                "link": link,
                                                "image": img,
                                                "rating": None,
                                                "review_count": None,
                                                "discount": discount_label,
                                                "discount_percent": discount_percent,
                                                "delivery_days": delivery_days,
                                                "purchase_count": purchase_count,
                                            })
                                            if len(offers) >= 3:
                                                raise StopIteration
                                    except Exception:
                                        continue
                    if offers:
                        return offers
            except StopIteration:
                return offers
            except Exception:
                # fall back to Selenium below
                pass
    except Exception:
        pass

    # 2) Fallback: Selenium dynamic scrape with time budget
    try:
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        driver = _new_driver(headless=True)
        try:
            driver.get(search_url)
            _try_accept_cookies(driver)
            try:
                WebDriverWait(driver, 8).until(
                    EC.any_of(
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'a[href*="/product/"]')),
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'a[href*="/catalog/"]')),
                        EC.presence_of_element_located((By.XPATH, "//*[contains(text(),'₹')]") ),
                    )
                )
            except Exception:
                pass
            start = time.time()
            anchors = driver.find_elements(By.CSS_SELECTOR, 'a[href*="/item/"], a[href*="/product/"], a[href*="/catalog/"]')
            # If nothing yet, scroll a couple times to trigger lazy load
            if len(anchors) < 2:
                for _ in range(2):
                    try:
                        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                        time.sleep(1)
                    except Exception:
                        pass
                    anchors = driver.find_elements(By.CSS_SELECTOR, 'a[href*="/item/"], a[href*="/product/"], a[href*="/catalog/"]')
                    if len(anchors) >= 2:
                        break
            print(f"Meesho Selenium anchors found: {len(anchors)}")
            # Time budget: if no anchors after ~6s overall, bail
            if len(anchors) == 0 and (time.time() - start) > 6:
                return offers
            # Heuristic extraction from container text
            for a in anchors[:15]:
                try:
                    href = a.get_attribute('href')
                    container = a
                    try:
                        container = a.find_element(By.XPATH, 'ancestor::div[contains(@class, "Card") or contains(@class, "card") or contains(@class, "Listing") or contains(@class, "Product")]')
                    except Exception:
                        pass
                    title = None
                    price = None
                    img = None
                    try:
                        img_el = container.find_element(By.CSS_SELECTOR, 'img')
                        img = img_el.get_attribute('src') or img_el.get_attribute('data-src')
                        if not title:
                            title = img_el.get_attribute('alt')
                    except Exception:
                        pass
                    if not title:
                        # fallback to first non-empty text line
                        lines = container.text.splitlines()
                        title = next((ln for ln in lines if len(ln.strip()) > 8), None)
                    if not title:
                        # final fallback from anchor
                        title = a.get_attribute('title') or a.text
                    # price: first ₹ in container
                    try:
                        txt = container.text
                        m = re.search(r"₹\s*([\d,]+)", txt)
                        if m:
                            price = m.group(1).replace(',', '')
                    except Exception:
                        pass
                    discount_label, discount_percent = _find_discount_from_texts(container.text)
                    delivery_days = _extract_delivery_days(container.text)
                    purchase_count = _extract_recent_purchases(container.text)
                    if title and price and href:
                        offers.append({
                            'vendor': 'Meesho',
                            'platform': 'Meesho',
                            'name': title.strip(),
                            'price': price,
                            'link': href,
                            'image': img,
                            'rating': None,
                            'review_count': None,
                            'discount': discount_label,
                            'discount_percent': discount_percent,
                            'delivery_days': delivery_days,
                            'purchase_count': purchase_count,
                        })
                        if len(offers) >= 3:
                            break
                except Exception:
                    continue
        finally:
            try:
                driver.quit()
            except Exception:
                pass
    except Exception as e:
        print(f"Meesho scraping error: {e}")
    return offers


def scrape_jiomart(product_name):
    """Scrape JioMart search results using fast static HTML first, then Selenium fallback."""
    q = re.sub(r"\s+", "%20", product_name.strip())
    search_url = f"https://www.jiomart.com/search/{q}"
    offers = []
    # 1) Fast path: static HTML parsing
    try:
        html = _fetch_html(search_url, timeout=8)
        if html:
            soup = BeautifulSoup(html, "html.parser")
            anchors = soup.select("a[href*='/p/']")
            seen = set()
            for a in anchors[:30]:
                try:
                    href = a.get('href')
                    if not href:
                        continue
                    href = _absolutize(href, "https://www.jiomart.com")
                    if href in seen:
                        continue
                    seen.add(href)
                    # Container: nearest product card
                    container = a
                    parent = a
                    for _ in range(6):
                        parent = getattr(parent, 'parent', None)
                        if not parent:
                            break
                        classes = parent.get('class', []) if hasattr(parent, 'get') else []
                        if any('product' in c or 'plp-card' in c for c in classes):
                            container = parent
                            break
                    # Title
                    title = None
                    t = container.select_one('h2, h3, .name, .title, .plp-prod-title')
                    if t and t.get_text():
                        title = t.get_text().strip()
                    if not title:
                        # Fallback: non-price line
                        lines = (container.get_text("\n") or '').splitlines()
                        title = next((ln.strip() for ln in lines if ln.strip() and '₹' not in ln and '%' not in ln and 'off' not in ln.lower()), None)
                    # Price
                    price = None
                    m = re.search(r"₹\s*([\d,]+)", container.get_text())
                    if m:
                        price = m.group(1).replace(',', '')
                    # Image
                    img_url = _get_image_from_container(container, a, origin="https://www.jiomart.com")
                    # Ratings & reviews
                    rating = None
                    review_count = None
                    r_el = container.select_one('[class*="rating"], span.rating, div.rating')
                    if r_el and r_el.get_text():
                        mm = re.search(r"(\d+(?:\.\d+)?)", r_el.get_text())
                        if mm:
                            try:
                                rating = float(mm.group(1))
                            except Exception:
                                rating = None
                    if rating is None:
                        rating = _extract_rating_from_aria(container)
                    rr_text = container.get_text()
                    mm2 = re.search(r"([\d,]+)\s+Ratings.*?([\d,]+)\s+Reviews", rr_text)
                    if mm2:
                        review_count = int(mm2.group(2).replace(',', ''))
                    if review_count is None:
                        m = re.search(r"([\d,.]+)\s+Reviews", rr_text, flags=re.I)
                        if m:
                            review_count = int(float(m.group(1).replace(',', '')))
                    if title and price and href:
                        text_block = container.get_text(" ") if container else a.get_text(" ")
                        discount_label, discount_percent = _find_discount_from_texts(text_block)
                        delivery_days = _extract_delivery_days(text_block)
                        is_best, best_label = _extract_best_seller(text_block)
                        purchase_count = _extract_recent_purchases(text_block)
                        offers.append({
                            'vendor': 'JioMart',
                            'platform': 'JioMart',
                            'name': title,
                            'price': price,
                            'link': href,
                            'image': img_url,
                            'rating': rating if rating is not None else 0,
                            'review_count': review_count if review_count is not None else 0,
                            'discount': discount_label,
                            'discount_percent': discount_percent,
                            'delivery_days': delivery_days,
                            'purchase_count': purchase_count,
                            'best_seller': bool(is_best),
                            'best_tag': best_label,
                        })
                        if len(offers) >= 3:
                            break
                except Exception:
                    continue
            if offers:
                return offers
    except Exception:
        pass

    # 2) Selenium fallback
    try:
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        driver = _new_driver(headless=True)
        try:
            driver.get(search_url)
            _try_accept_cookies(driver)
            try:
                WebDriverWait(driver, 10).until(
                    EC.any_of(
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'a[href*="/p/"]')),
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'div.product-card')),
                    )
                )
            except Exception:
                pass
            anchors = driver.find_elements(By.CSS_SELECTOR, 'a[href*="/p/"]')
            if not anchors:
                cards = driver.find_elements(By.CSS_SELECTOR, 'div.product-card')
                for c in cards:
                    try:
                        anchors.extend(c.find_elements(By.CSS_SELECTOR, 'a[href*="/p/"]'))
                    except Exception:
                        continue
            start_time = time.time()
            for a in anchors[:20]:
                try:
                    href = a.get_attribute('href')
                    container = a
                    try:
                        container = a.find_element(By.XPATH, 'ancestor::div[contains(@class, "product")]')
                    except Exception:
                        pass
                    title = None
                    img = None
                    price = None
                    try:
                        img_el = container.find_element(By.CSS_SELECTOR, 'img')
                        img = (
                            img_el.get_attribute('src')
                            or img_el.get_attribute('data-src')
                            or img_el.get_attribute('srcset')
                            or img_el.get_attribute('data-srcset')
                        )
                        if img and ' ' in img:
                            img = img.split(' ')[0]
                        title = img_el.get_attribute('alt') or title
                    except Exception:
                        pass
                    if not title:
                        try:
                            title_el = container.find_element(By.CSS_SELECTOR, 'h2, h3, .name, .title')
                            title = title_el.text.strip()
                        except Exception:
                            # fallback to first non-empty text line
                            lines = container.text.splitlines()
                            title = next((ln for ln in lines if len(ln.strip()) > 8), None)
                    try:
                        txt = container.text
                        m = re.search(r"₹\s*([\d,]+)", txt)
                        if m:
                            price = m.group(1).replace(',', '')
                    except Exception:
                        pass
                    # Optional: parse reviews if present
                    try:
                        m = re.search(r"([\d,]+)\s+Ratings.*?([\d,]+)\s+Reviews", container.text)
                        if m:
                            review_count = int(m.group(2).replace(',', ''))
                        else:
                            review_count = None
                    except Exception:
                        review_count = None
                    if title and price and href:
                        container_text = container.text if container else a.text
                        discount_label, discount_percent = _find_discount_from_texts(container_text)
                        delivery_days = _extract_delivery_days(container_text)
                        is_best, best_label = _extract_best_seller(container_text)
                        purchase_count = _extract_recent_purchases(container_text)
                        offers.append({
                            'vendor': 'JioMart',
                            'platform': 'JioMart',
                            'name': title,
                            'price': price,
                            'link': href,
                            'image': img,
                            'rating': None,
                            'review_count': review_count,
                            'discount': discount_label,
                            'discount_percent': discount_percent,
                            'delivery_days': delivery_days,
                            'purchase_count': purchase_count,
                            'best_seller': bool(is_best),
                            'best_tag': best_label,
                        })
                        if len(offers) >= 3:
                            break
                    if time.time() - start_time > 7:
                        break
                except Exception:
                    continue
        finally:
            try:
                driver.quit()
            except Exception:
                pass
    except Exception as e:
        print(f"JioMart scraping error: {e}")
    return offers

def search_all_platforms(product_name: str, platforms: Optional[Sequence[str]] = None) -> list[dict]:
    scraper_map = {
        "amazon": scrape_amazon,
        "flipkart": scrape_flipkart,
        "meesho": scrape_meesho,
        "jiomart": scrape_jiomart,
    }
    if platforms:
        normalized = [p.lower() for p in platforms if isinstance(p, str)]
        funcs = [scraper_map[key] for key in normalized if key in scraper_map]
        if not funcs:
            funcs = list(scraper_map.values())
    else:
        funcs = list(scraper_map.values())

    if not funcs:
        return []

    max_workers = min(len(funcs), 4) if len(funcs) > 0 else 2
    results: list[list[dict]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers or 2) as executor:
        futures = [executor.submit(fn, product_name) for fn in funcs]
        for fut in concurrent.futures.as_completed(futures):
            try:
                results.append(fut.result())
            except Exception:
                results.append([])

    offers = [offer for sublist in results for offer in sublist if offer]
    deduped: list[dict] = []
    link_index: dict[str, int] = {}
    for raw_offer in offers:
        offer = _prepare_offer_fields(raw_offer)
        link = offer.get("link")
        if not link:
            deduped.append(offer)
            continue
        if link in link_index:
            existing = deduped[link_index[link]]
            new_price = offer.get("price_value")
            existing_price = existing.get("price_value")
            if new_price is not None and (existing_price is None or new_price < existing_price):
                deduped[link_index[link]] = offer
                existing = offer
            else:
                for key in ("discount", "discount_percent", "delivery_days", "purchase_count", "image", "rating", "review_count"):
                    if existing.get(key) in (None, "", 0) and offer.get(key) not in (None, "", 0):
                        existing[key] = offer.get(key)
                if existing.get("price_value") is None and offer.get("price_value") is not None:
                    existing["price_value"] = offer.get("price_value")
        else:
            link_index[link] = len(deduped)
            deduped.append(offer)

    deduped.sort(key=lambda o: o.get("price_value") if o.get("price_value") is not None else float('inf'))
    for offer in deduped:
        offer.pop("price_value", None)
    return deduped

def _normalize_number(x):
    try:
        return float(str(x).replace('₹','').replace(',','').strip())
    except Exception:
        return None

def score_and_rank_offers(offers):
    """
    Compute a composite score for each offer using price, rating, and review_count.
    Returns a new sorted list (descending by score) with 'score' added to each offer.
    """
    # Price normalization
    prices = [p for p in [_normalize_number(o.get('price')) for o in offers] if p is not None and p > 0]
    if not prices:
        prices = [1.0]
    min_price = min(prices)
    max_reviews = max([o.get('review_count') or 0 for o in offers] + [1])
    discounts = [o.get('discount_percent') for o in offers if o.get('discount_percent')]
    max_discount = max(discounts) if discounts else 0
    deliveries = [o.get('delivery_days') for o in offers if isinstance(o.get('delivery_days'), (int, float))]
    max_delivery = max(deliveries) if deliveries else None
    purchases = [o.get('purchase_count') for o in offers if o.get('purchase_count')]
    max_purchase = max(purchases) if purchases else 0

    ranked = []
    for o in offers:
        price = _normalize_number(o.get('price')) or float('inf')
        price_score = min_price / price if price and price != float('inf') else 0
        rating = o.get('rating') or 0
        rating_score = max(0.0, min(1.0, float(rating) / 5.0))
        reviews_norm = (o.get('review_count') or 0) / max_reviews if max_reviews else 0
        if max_discount:
            discount_score = (o.get('discount_percent') or 0) / max_discount
        else:
            discount_score = 0
        if max_delivery and max_delivery > 0:
            delivery_days = o.get('delivery_days')
            if isinstance(delivery_days, (int, float)):
                delivery_score = max(0.0, 1 - (float(delivery_days) / float(max_delivery)))
            else:
                delivery_score = 0
        else:
            delivery_score = 0
        if max_purchase:
            purchase_score = (o.get('purchase_count') or 0) / max_purchase
        else:
            purchase_score = 0
        best_bonus = 0.03 if o.get('best_seller') else 0.0
        score = (
            0.45 * price_score
            + 0.2 * rating_score
            + 0.1 * reviews_norm
            + 0.1 * discount_score
            + 0.075 * delivery_score
            + 0.075 * purchase_score
            + best_bonus
        )
        no = dict(o)
        no['score'] = round(score, 4)
        no['_contrib'] = {
            'price_score': round(0.45 * price_score, 4),
            'rating_score': round(0.2 * rating_score, 4),
            'reviews_score': round(0.1 * reviews_norm, 4),
            'discount_score': round(0.1 * discount_score, 4),
            'delivery_score': round(0.075 * delivery_score, 4),
            'popularity_score': round(0.075 * purchase_score, 4),
            'badge_bonus': round(best_bonus, 4),
        }
        ranked.append(no)

    ranked.sort(key=lambda x: x['score'], reverse=True)
    return ranked

def explain_best_offer(all_offers: list[dict], best_offer: dict) -> dict:
    """Generate an XAI-style explanation for why best_offer was recommended.
    Uses the same factors as score_and_rank_offers and compares against peers.
    Returns a dict with 'summary', 'factors', and 'context'.
    """
    try:
        if not all_offers or not best_offer:
            return {"summary": "No explanation available", "factors": [], "context": {}}

        # Normalize numeric fields for comparisons
        prices = [p for p in [_normalize_number(o.get('price')) for o in all_offers] if p is not None and p > 0]
        min_price = min(prices) if prices else None
        max_reviews = max([o.get('review_count') or 0 for o in all_offers] + [1])
        max_discount = max([o.get('discount_percent') or 0 for o in all_offers] + [0])
        deliveries = [o.get('delivery_days') for o in all_offers if isinstance(o.get('delivery_days'), (int, float))]
        max_delivery = max(deliveries) if deliveries else None
        max_purchase = max([o.get('purchase_count') or 0 for o in all_offers] + [0])

        price = _normalize_number(best_offer.get('price')) or float('inf')
        rating = best_offer.get('rating') or 0
        reviews = best_offer.get('review_count') or 0
        discount_pct = best_offer.get('discount_percent') or 0
        delivery_days = best_offer.get('delivery_days') if isinstance(best_offer.get('delivery_days'), (int, float)) else None
        purchase_count = best_offer.get('purchase_count') or 0
        best_seller = bool(best_offer.get('best_seller'))

        # Compute normalized components similar to scoring
        price_score_raw = (min_price / price) if (min_price and price and price != float('inf')) else 0
        rating_score_raw = max(0.0, min(1.0, float(rating) / 5.0))
        reviews_norm = (reviews / max_reviews) if max_reviews else 0
        discount_score_raw = (discount_pct / max_discount) if max_discount else 0
        delivery_score_raw = 0
        if max_delivery and max_delivery > 0 and isinstance(delivery_days, (int, float)):
            delivery_score_raw = max(0.0, 1 - (float(delivery_days) / float(max_delivery)))
        popularity_score_raw = (purchase_count / max_purchase) if max_purchase else 0
        badge_bonus = 1.0 if best_seller else 0.0

        weights = {
            'price': 0.45,
            'rating': 0.2,
            'reviews': 0.1,
            'discount': 0.1,
            'delivery': 0.075,
            'popularity': 0.075,
            'badge': 0.03,
        }

        factors = [
            {
                'name': 'Price',
                'value': price,
                'comparison': f"lowest={min_price}",
                'weight': weights['price'],
                'contribution': round(weights['price'] * price_score_raw, 4),
                'reason': 'Lower price contributes more to the score',
            },
            {
                'name': 'Rating',
                'value': rating,
                'comparison': 'max=5.0',
                'weight': weights['rating'],
                'contribution': round(weights['rating'] * rating_score_raw, 4),
                'reason': 'Higher rating improves confidence',
            },
            {
                'name': 'Reviews',
                'value': reviews,
                'comparison': f"max={max_reviews}",
                'weight': weights['reviews'],
                'contribution': round(weights['reviews'] * reviews_norm, 4),
                'reason': 'More reviews indicate stronger evidence',
            },
            {
                'name': 'Discount',
                'value': discount_pct,
                'comparison': f"max={max_discount}",
                'weight': weights['discount'],
                'contribution': round(weights['discount'] * discount_score_raw, 4),
                'reason': 'Higher discount increases value',
            },
            {
                'name': 'Delivery Speed',
                'value': delivery_days,
                'comparison': f"worst={max_delivery} days" if max_delivery is not None else None,
                'weight': weights['delivery'],
                'contribution': round(weights['delivery'] * delivery_score_raw, 4),
                'reason': 'Faster delivery is preferred',
            },
            {
                'name': 'Popularity',
                'value': purchase_count,
                'comparison': f"max={max_purchase}",
                'weight': weights['popularity'],
                'contribution': round(weights['popularity'] * popularity_score_raw, 4),
                'reason': 'Recent purchases suggest demand',
            },
            {
                'name': 'Badge',
                'value': 'Best Seller' if best_seller else None,
                'comparison': None,
                'weight': weights['badge'],
                'contribution': round(weights['badge'] * badge_bonus, 4),
                'reason': 'Best Seller/Choice badge adds a small bonus',
            },
        ]

        # Build human-readable summary
        highlights = []
        if min_price is not None and price == min_price:
            highlights.append('lowest price')
        if rating and rating >= 4.2:
            highlights.append(f'good rating {rating}/5')
        if reviews and reviews >= max(100, int(0.2 * max_reviews)):
            highlights.append(f'{reviews} reviews')
        if discount_pct and discount_pct >= max_discount * 0.7:
            highlights.append(f'{int(discount_pct)}% discount')
        if isinstance(delivery_days, (int, float)) and (max_delivery is None or delivery_days <= max(1, 0.4 * max_delivery)):
            highlights.append(f'fast delivery (~{int(delivery_days)} days)')
        if best_seller:
            highlights.append('best-seller badge')

        summary = "Selected as best offer due to " + ", ".join(highlights) + "."
        return {
            'summary': summary,
            'factors': factors,
            'context': {
                'offer_count': len(all_offers),
                'weights': weights,
            }
        }
    except Exception:
        return {"summary": "Explanation generation failed", "factors": [], "context": {}}


from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException


def fetch_amazon_orders(count=5):
    from app.database import SessionLocal
    from app.models import Product, ECommerceOrder
    db = SessionLocal()
    options = _build_chrome_options(headless=False) or webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    profile_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "chrome_profile"))
    options.add_argument(f"--user-data-dir={profile_dir}")
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

    driver.get("https://www.amazon.in/gp/your-account/order-history")
    try:
        WebDriverWait(driver, 30).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "a.a-button-text[href*='/your-orders/pop']"))
        )
        print("Orders page detected. Starting extraction...")
    except TimeoutException:
        driver.get("https://www.amazon.in/ap/signin")
        print("Please log in to your Amazon account in the opened browser window.")
        try:
            WebDriverWait(driver, 600).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "a.a-button-text[href*='/your-orders/pop']"))
            )
            print("Orders page detected. Starting extraction...")
        except TimeoutException:
            print("Timeout: Orders page not detected. Please make sure you are on the orders page.")
            driver.quit()
            db.close()
            return []

    max_orders = count
    collected_links = []
    view_item_links = driver.find_elements(By.CSS_SELECTOR, "a.a-button-text[href*='/your-orders/pop']")
    for view_item_elem in view_item_links[:max_orders]:
        item_url = view_item_elem.get_attribute("href")
        if item_url and item_url.startswith("/"):
            item_url = "https://www.amazon.in" + item_url
        if item_url and item_url not in collected_links:
            collected_links.append(item_url)

    for item_url in collected_links:
        try:
            driver.get(item_url)
            order_details_elem = WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "a.a-size-base-plus.a-link-normal[href*='/gp/css/order-details']"))
            )
            order_details_url = order_details_elem.get_attribute("href")
            if order_details_url.startswith("/"):
                order_details_url = "https://www.amazon.in" + order_details_url
            driver.get(order_details_url)
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "a.a-link-normal[href*='/dp/']"))
            )
            # Extract order_id from the order details page
            order_id = None
            try:
                # Try common selectors for order ID
                order_id_elem = driver.find_element(By.XPATH, "//*[contains(text(), 'Order #') or contains(text(), 'Order ID')]")
                order_id_text = order_id_elem.text.strip()
                import re
                match = re.search(r'(Order #|Order ID)[:\s]*([A-Z0-9-]+)', order_id_text)
                if match:
                    order_id = match.group(2)
            except Exception:
                pass
            # Try to capture delivery status/date text if present
            delivery_text = None
            try:
                # Common patterns: "Arriving ...", "Delivered ...", "Delivery date ..."
                candidates = driver.find_elements(By.XPATH, 
                    "//span[contains(., 'Arriving') or contains(., 'Arrives') or contains(., 'Delivered') or contains(., 'Delivery')]"
                )
                for el in candidates:
                    t = el.text.strip()
                    if t and len(t) >= 6:
                        delivery_text = t
                        break
            except Exception:
                delivery_text = None

            right_grids = driver.find_elements(By.CSS_SELECTOR, "div[data-component='purchasedItemsRightGrid']")
            for right_grid in right_grids:
                try:
                    name_elem = right_grid.find_element(By.CSS_SELECTOR, "div[data-component='itemTitle'] a")
                    product_name = name_elem.text.strip()
                    link = name_elem.get_attribute("href")
                    price = ""
                    try:
                        price_elem = right_grid.find_element(By.CSS_SELECTOR, "span.a-offscreen")
                        price = price_elem.text.strip()
                    except Exception:
                        try:
                            price_elem = right_grid.find_element(By.CSS_SELECTOR, "span[aria-hidden='true']")
                            price = price_elem.text.strip()
                        except Exception:
                            price = ""
                    if not price:
                        try:
                            price_elems = right_grid.find_elements(By.CSS_SELECTOR, "span.a-offscreen")
                            for pe in price_elems:
                                price_text = pe.text.strip()
                                if price_text and '₹' in price_text:
                                    price = price_text
                                    break
                            if not price:
                                price_elems = right_grid.find_elements(By.CSS_SELECTOR, "span[aria-hidden='true']")
                                for pe in price_elems:
                                    price_text = pe.text.strip()
                                    if price_text and '₹' in price_text:
                                        price = price_text
                                        break
                        except Exception:
                            pass
                    if not price:
                        try:
                            rows = driver.find_elements(By.XPATH, "//div[contains(., 'Order Summary')]//tr")
                            for row in rows:
                                cells = row.find_elements(By.TAG_NAME, "td")
                                if len(cells) >= 2:
                                    label = cells[0].text.strip()
                                    value = cells[1].text.strip()
                                    if 'Grand Total' in label and '₹' in value:
                                        price = value
                                        break
                            if not price:
                                order_summary_elem = driver.find_element(By.XPATH, "//h3[contains(text(), 'Order Summary')]/following-sibling::*")
                                price_elems = order_summary_elem.find_elements(By.CSS_SELECTOR, "span.a-size-base.a-color-base.a-text-bold")
                                for pe in price_elems:
                                    price_text = pe.text.strip()
                                    if price_text and '₹' in price_text:
                                        price = price_text
                                        break
                        except Exception:
                            price = ""
                    cheaper_offers = find_cheaper_offers(product_name)
                    # Store in Product table if not already present
                    existing = db.query(Product).filter_by(name=product_name, vendor="Amazon", product_link=link).first()
                    if not existing:
                        prod = Product(
                            name=product_name,
                            product_link=link,
                            price=float(price.replace('₹','').replace(',','')) if price else None,
                            vendor="Amazon",
                            platform="Amazon",
                            description=None,
                            email_extract=None,
                            order_id=order_id
                        )
                        db.add(prod)
                        db.commit()
                        db.refresh(prod)
                    # Store in ECommerceOrder table only if order_id is present
                    if order_id:
                        order_existing = db.query(ECommerceOrder).filter_by(order_id=order_id, vendor="Amazon", platform="Amazon").first()
                        if not order_existing:
                            order_obj = ECommerceOrder(
                                order_id=order_id,
                                vendor="Amazon",
                                platform="Amazon",
                                order_date=None,
                                total_amount=float(price.replace('₹','').replace(',','')) if price else None,
                                status=delivery_text,
                                raw_data=f"Product: {product_name}, Link: {link}, Price: {price}, Delivery: {delivery_text or ''}"
                            )
                            db.add(order_obj)
                            db.commit()
                            db.refresh(order_obj)
                except Exception:
                    continue
        except Exception:
            continue
    driver.quit()
    # Return all products from DB (not deleted)
    products = db.query(Product).filter_by(is_deleted=0, platform="Amazon").all()
    result = []
    for prod in products:
        result.append({
            "id": prod.id,
            "name": prod.name,
            "product_link": prod.product_link,
            "price": prod.price,
            "vendor": prod.vendor,
            "platform": prod.platform,
            # Try to include latest delivery status from ECommerceOrder if available
            "delivery_info": None,
            "cheaper_offers": find_cheaper_offers(prod.name)
        })
    # Populate delivery info by matching on order_id when possible
    try:
        orders_map = {}
        for o in db.query(ECommerceOrder).filter_by(vendor="Amazon", platform="Amazon").all():
            if o.order_id:
                orders_map[o.order_id] = (o.status or None)
        for item in result:
            # Attempt to find order_id embedded in product name text
            try:
                import re
                m = re.search(r"(\d{3}-\d{7}-\d{7})", item.get("name") or "")
                if m and m.group(1) in orders_map:
                    item["delivery_info"] = orders_map[m.group(1)]
            except Exception:
                pass
    except Exception:
        pass
    db.close()
    return result

def find_cheaper_offers(product_name, product_link=None):
    """
    Search Google for the product name and product link, and check if other e-commerce platforms (e.g., Flipkart, Snapdeal, Reliance Digital, Croma, TataCliq) are selling the same product at a cheaper rate.
    Return a list of offers with platform, price, and link.
    """
    import requests
    from bs4 import BeautifulSoup
    offers = []
    headers = {"User-Agent": "Mozilla/5.0"}

    # Try to extract model/brand from product_link for more accurate search
    search_query = product_name
    if product_link:
        import re
        # Example: extract ASIN or model from Amazon link
        asin_match = re.search(r'/dp/([A-Z0-9]{10})', product_link)
        if asin_match:
            search_query += f" {asin_match.group(1)}"
        # Example: extract model from Flipkart/Croma/other links if possible
        model_match = re.search(r'model=([A-Za-z0-9\-]+)', product_link)
        if model_match:
            search_query += f" {model_match.group(1)}"

    # Flipkart offer detection
    flipkart_url = f"https://www.flipkart.com/search?q={search_query.replace(' ', '+')}"
    try:
        resp = requests.get(flipkart_url, timeout=10, headers=headers)
        soup = BeautifulSoup(resp.text, "html.parser")
        product_cards = soup.find_all("div", {"class": "_1AtVbE col-12-12"})
        for card in product_cards:
            title_elem = card.find("div", {"class": "_4rR01T"})
            price_elem = card.find("div", {"class": "_30jeq3 _1_WHN1"})
            offer_elem = card.find("div", {"class": "_3Ay6Sb"})
            link_elem = card.find("a", {"class": "_1fQZEK"})
            if title_elem and price_elem and link_elem:
                offer = {
                    "vendor": "Flipkart",
                    "title": title_elem.text.strip(),
                    "price": price_elem.text.strip(),
                    "link": "https://www.flipkart.com" + link_elem.get("href"),
                    "discount": offer_elem.text.strip() if offer_elem else None
                }
                offers.append(offer)
                break
    except Exception as e:
        print(f"Flipkart scraping error: {e}")

    # Croma offer detection
    croma_url = f"https://www.croma.com/search/?text={search_query.replace(' ', '+')}"
    try:
        resp = requests.get(croma_url, timeout=10, headers=headers)
        soup = BeautifulSoup(resp.text, "html.parser")
        product_card = soup.find("li", {"class": "product-item"})
        if product_card:
            title_elem = product_card.find("h3", {"class": "product-title"})
            price_elem = product_card.find("span", {"class": "amount"})
            link_elem = product_card.find("a", {"class": "product-item-link"})
            if title_elem and price_elem and link_elem:
                offer = {
                    "vendor": "Croma",
                    "title": title_elem.text.strip(),
                    "price": price_elem.text.strip(),
                    "link": link_elem.get("href")
                }
                offers.append(offer)
    except Exception as e:
        print(f"Croma scraping error: {e}")

    # Reliance Digital offer detection
    reliance_url = f"https://www.reliancedigital.in/search?q={search_query.replace(' ', '+')}"
    try:
        resp = requests.get(reliance_url, timeout=10, headers=headers)
        soup = BeautifulSoup(resp.text, "html.parser")
        product_card = soup.find("div", {"class": "sp__product-box"})
        if product_card:
            title_elem = product_card.find("a", {"class": "sp__product-title"})
            price_elem = product_card.find("span", {"class": "TextWeb__Text-sc-1cyx778-0 gkCjZv"})
            link_elem = product_card.find("a", {"class": "sp__product-title"})
            if title_elem and price_elem and link_elem:
                offer = {
                    "vendor": "Reliance Digital",
                    "title": title_elem.text.strip(),
                    "price": price_elem.text.strip(),
                    "link": "https://www.reliancedigital.in" + link_elem.get("href")
                }
                offers.append(offer)
    except Exception as e:
        print(f"Reliance Digital scraping error: {e}")

    # TataCliq offer detection
    tatacliq_url = f"https://www.tatacliq.com/search/?searchCategory=all&text={search_query.replace(' ', '+')}"
    try:
        resp = requests.get(tatacliq_url, timeout=10, headers=headers)
        soup = BeautifulSoup(resp.text, "html.parser")
        product_card = soup.find("div", {"class": "ProductModule__productBox"})
        if product_card:
            title_elem = product_card.find("a", {"class": "ProductModule__productName"})
            price_elem = product_card.find("span", {"class": "ProductModule__price"})
            link_elem = product_card.find("a", {"class": "ProductModule__productName"})
            if title_elem and price_elem and link_elem:
                offer = {
                    "vendor": "TataCliq",
                    "title": title_elem.text.strip(),
                    "price": price_elem.text.strip(),
                    "link": "https://www.tatacliq.com" + link_elem.get("href")
                }
                offers.append(offer)
    except Exception as e:
        print(f"TataCliq scraping error: {e}")

    return offers
