"""Basic test for Product Search Alpha endpoint logic.

This test calls the FastAPI route function directly to avoid needing
to spin up the ASGI server. It relies on a live SERP API call; if the
external API is unreachable the test will still validate returned
structure (empty results scenario).
"""
import sys
import os

# Ensure project root on path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

from app.routes.enhanced import product_search_alpha  # type: ignore


def test_product_search_alpha_basic():
    resp = product_search_alpha(q="smartphone", limit=5, debug=0)
    assert isinstance(resp, dict)
    assert resp.get('query') == 'smartphone'
    assert 'results' in resp
    assert isinstance(resp['results'], list)
    if resp['results']:
        first = resp['results'][0]
        # Minimal expected keys for card rendering
        for k in ['title', 'price', 'link', 'vendor']:
            assert k in first
        # Best recommendation should be present when results exist
        assert 'best_recommendation' in resp
        if resp['best_recommendation']:
            assert 'price' in resp['best_recommendation']
            assert 'vendor' in resp['best_recommendation']


if __name__ == "__main__":
    test_product_search_alpha_basic()