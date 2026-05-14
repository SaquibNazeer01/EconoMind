# app/services/history_miner.py
from __future__ import annotations
import os
import re
import json
import shutil
import sqlite3
from datetime import datetime, timedelta
from typing import Optional, Tuple
from urllib.parse import urlparse, parse_qs

from sqlalchemy.orm import Session
from ..models import UserEvent, EventIngestionCursor

# Chrome stores times as microseconds since Jan 1, 1601 (UTC) (Chrome/WebKit time)
CHROME_EPOCH = datetime(1601, 1, 1)

def chrome_time_to_dt(microseconds: int) -> datetime:
    try:
        return CHROME_EPOCH + timedelta(microseconds=int(microseconds))
    except Exception:
        return datetime.utcnow()

def _get_chrome_history_path(profile_name: str = "Default") -> Optional[str]:
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        return None
    base = os.path.join(local, "Google", "Chrome", "User Data", profile_name)
    path = os.path.join(base, "History")
    return path if os.path.exists(path) else None

def list_chrome_profiles() -> list[dict]:
    """Return list of available Chrome profiles that have a History file."""
    results: list[dict] = []
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        return results
    root = os.path.join(local, "Google", "Chrome", "User Data")
    if not os.path.isdir(root):
        return results
    try:
        for name in os.listdir(root):
            # Profiles typically: 'Default', 'Profile 1', 'Profile 2', etc.
            p = os.path.join(root, name, "History")
            if os.path.isfile(p):
                try:
                    stat = os.stat(p)
                    results.append({
                        "name": name,
                        "path": p,
                        "size": stat.st_size,
                        "mtime": datetime.fromtimestamp(stat.st_mtime).isoformat()
                    })
                except Exception:
                    results.append({"name": name, "path": p, "size": None})
    except Exception:
        pass
    # Ensure Default listed first
    results.sort(key=lambda x: (0 if x.get("name") == "Default" else 1, x.get("name")))
    return results

def count_history_urls(profile_name: str = "Default") -> int:
    """Quickly count rows in urls table for a profile's History DB (using a copy)."""
    hist_path = _get_chrome_history_path(profile_name)
    if not hist_path:
        return 0
    tmp = hist_path + ".copy"
    try:
        shutil.copy2(hist_path, tmp)
    except Exception:
        return 0
    try:
        con = sqlite3.connect(tmp)
        cur = con.cursor()
        cur.execute("SELECT COUNT(1) FROM urls")
        n = cur.fetchone()[0]
        con.close()
        return int(n or 0)
    except Exception:
        return 0
    finally:
        try:
            os.remove(tmp)
        except Exception:
            pass

ECOM_DOMAINS = {
    # Existing domains
    "amazon.in": {
        "search_paths": ["/s"],
        "product_markers": ["/dp/", "/gp/"],
        "search_params": ["k", "field-keywords"],
    },
    "flipkart.com": {
        "search_paths": ["/search"],
        "product_markers": ["/p/"],
        "search_params": ["q"],
    },
    "jiomart.com": {
        "search_paths": ["/search"],
        "product_markers": ["/p/"],
        "search_params": ["q"],
    },
    # Newly added domains for broader coverage
    "myntra.com": {
        "search_paths": ["/search"],
        "product_markers": ["/buy/", "/men/", "/women/"],  # heuristics
        "search_params": ["search"],
    },
    "ajio.com": {
        "search_paths": ["/search"],
        "product_markers": ["/p/"],
        "search_params": ["text", "q"],
    },
    "tatacliq.com": {
        "search_paths": ["/search"],
        "product_markers": ["/p-", "/product/"],
        "search_params": ["searchText", "searchPhrase", "q"],
    },
    "croma.com": {
        "search_paths": ["/search"],
        "product_markers": ["/p/"],
        "search_params": ["q"],
    },
    "reliancedigital.in": {
        "search_paths": ["/search"],
        "product_markers": ["/p/", "/product/"],
        "search_params": ["q"],
    },
    "snapdeal.com": {
        "search_paths": ["/search"],
        "product_markers": ["/product/"],
        "search_params": ["keyword", "q"],
    },
}

GOOGLE_DOMAINS = {"google.com", "google.co.in"}


def _classify_url(url: str) -> Tuple[str, Optional[str]]:
    """Return (event_type, query) based on URL pattern. event_type in {'google_search','site_search','product_view','site_visit'}"""
    try:
        u = urlparse(url)
        host = (u.netloc or '').lower()
        path = u.path or ''
        qs = parse_qs(u.query or '')
        # Google search
        if any(host.endswith(g) for g in GOOGLE_DOMAINS) and path.startswith('/search'):
            q = qs.get('q', [None])[0]
            return ('google_search', q)
        # E-commerce
        for dom, spec in ECOM_DOMAINS.items():
            if dom in host:
                # product page
                if any(marker in path for marker in spec['product_markers']):
                    return ('product_view', None)
                # search page
                if any(path.startswith(p) for p in spec['search_paths']):
                    for p in spec['search_params']:
                        if p in qs:
                            return ('site_search', qs[p][0])
                    return ('site_search', None)
        return ('site_visit', None)
    except Exception:
        return ('site_visit', None)


def scan_chrome_history(db: Session, user_id: int, profile_name: str = "Default", max_rows: int = 5000) -> int:
    """Scan Chrome History for a profile and persist incremental events. Returns number of events added."""
    hist_path = _get_chrome_history_path(profile_name)
    if not hist_path:
        return 0

    # Get last cursor
    source_key = f"chrome:{profile_name}"
    cursor = db.query(EventIngestionCursor).filter_by(user_id=user_id, source=source_key).first()
    last_pos = int(cursor.cursor) if cursor and cursor.cursor and cursor.cursor.isdigit() else 0

    # Copy DB to temp to avoid lock
    tmp = hist_path + ".copy"
    try:
        shutil.copy2(hist_path, tmp)
    except Exception:
        return 0

    added = 0
    try:
        con = sqlite3.connect(tmp)
        cur = con.cursor()
        # last_visit_time is in microseconds since 1601
        if last_pos > 0:
            cur.execute("SELECT url, title, last_visit_time FROM urls WHERE last_visit_time > ? ORDER BY last_visit_time ASC LIMIT ?", (last_pos, max_rows))
        else:
            cur.execute("SELECT url, title, last_visit_time FROM urls ORDER BY last_visit_time DESC LIMIT ?", (max_rows,))
        rows = cur.fetchall()
        max_seen = last_pos
        for url, title, lvt in rows:
            if not url:
                continue
            dt = chrome_time_to_dt(lvt)
            host = urlparse(url).netloc.lower() if url else None
            event_type, query = _classify_url(url)
            # Persist as UserEvent
            ev = UserEvent(
                user_id=user_id,
                event_type=event_type,
                source=source_key,
                url=url[:1024],
                domain=host[:255] if host else None,
                query=(query or '')[:512] if query else None,
                payload=None,
                ts=dt,
            )
            db.add(ev)
            added += 1
            if isinstance(lvt, int) and lvt > max_seen:
                max_seen = lvt
        con.close()
        # Update cursor
        if added > 0:
            if cursor is None:
                cursor = EventIngestionCursor(user_id=user_id, source=source_key, profile_name=profile_name, cursor=str(max_seen))
                db.add(cursor)
            else:
                cursor.cursor = str(max_seen)
            db.commit()
        else:
            db.rollback()
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
    finally:
        try:
            os.remove(tmp)
        except Exception:
            pass
    return added
