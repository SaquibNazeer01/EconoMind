// Deals tab stays API-only; this helper just talks to the backend fast endpoint and caches the latest result.

const CACHE_KEY = 'economind_interest_deals_cache_v3';

export function loadCachedDeals() {
  try {
    const raw = localStorage.getItem(CACHE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || !Array.isArray(parsed.deals)) return null;
    return parsed;
  } catch {
    return null;
  }
}

export function saveCachedDeals(payload) {
  try {
    localStorage.setItem(CACHE_KEY, JSON.stringify(payload || {}));
  } catch {}
}

async function fetchJson(url) {
  const resp = await fetch(url);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

export async function fetchInterestDeals({ apiBase, userId, maxTerms = 6, maxPerInterest = 6 }) {
  const params = new URLSearchParams();
  params.set('max_terms', String(maxTerms));
  params.set('limit_per_term', String(Math.min(12, Math.max(3, maxPerInterest))));

  const fastUrl = `${apiBase}/enhanced/deals-api/${userId}?${params.toString()}`;
  let fastResponse = null;
  let fetchError = null;
  try {
    // Query API-only backend (SerpAPI-based). Keep lightweight and fast.
    fastResponse = await fetchJson(fastUrl);
  } catch (err) {
    fetchError = err;
  }

  if (fastResponse && Array.isArray(fastResponse.deals) && fastResponse.deals.length > 0) {
    const refreshedAt = new Date().toISOString();
    saveCachedDeals({
      timestamp: Date.now(),
      lastRefreshed: refreshedAt,
      deals: fastResponse.deals,
      terms: fastResponse.terms_used || [],
      counts: fastResponse.counts || {}
    });
    return {
      deals: fastResponse.deals,
      termsUsed: fastResponse.terms_used || [],
      counts: fastResponse.counts || {},
      lastRefreshed: refreshedAt,
      error: null
    };
  }

  // SERP-only mode: no scraping/live fallback.

  const cached = loadCachedDeals();
  if (cached && Array.isArray(cached.deals) && cached.deals.length > 0) {
    return {
      deals: cached.deals,
      termsUsed: cached.terms || [],
      counts: cached.counts || {},
      lastRefreshed: cached.lastRefreshed || null,
      error: fetchError ? (fetchError.message || String(fetchError)) : 'No SERP results; using last cached deals.'
    };
  }

  return {
    deals: [],
    termsUsed: fastResponse?.terms_used || [],
    counts: fastResponse?.counts || {},
    lastRefreshed: null,
    error: fetchError ? (fetchError.message || String(fetchError)) : 'No SERP results available.'
  };
}
