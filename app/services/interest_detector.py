# app/services/interest_detector.py
from typing import List, Dict, Optional
import re
from collections import Counter
from datetime import datetime
from ..ai_services import nlp_processor
from ..models import UserEvent

class InterestDetector:
    """Detect user interests based on spending patterns"""
    
    def detect_interests(self, transactions: List) -> Dict[str, List]:
        """Detect user interests from transaction history"""
        interests = {
            'categories': [],
            'brands': [],
            'price_ranges': [],
            'shopping_patterns': []
        }
        
        if not transactions:
            return interests
        
        # Analyze categories
        category_counter = Counter()
        for transaction in transactions:
            if transaction.category:
                category_counter[transaction.category] += transaction.amount
        
        interests['categories'] = [
            {'category': cat, 'total_spent': amount}
            for cat, amount in category_counter.most_common(5)
        ]
        
        # Detect brands from descriptions
        brand_keywords = {
            'apple': ['iphone', 'macbook', 'ipad', 'apple'],
            'samsung': ['samsung', 'galaxy'],
            'nike': ['nike', 'air max'],
            'adidas': ['adidas'],
            'zara': ['zara'],
            'h&m': ['h&m', 'hm'],
            'dyson': ['dyson'],
            'bosch': ['bosch']
        }
        
        brand_counter = Counter()
        for transaction in transactions:
            if transaction.description:
                desc_lower = transaction.description.lower()
                for brand, keywords in brand_keywords.items():
                    if any(keyword in desc_lower for keyword in keywords):
                        brand_counter[brand] += transaction.amount
        
        interests['brands'] = [
            {'brand': brand, 'total_spent': amount}
            for brand, amount in brand_counter.most_common(5)
        ]
        
        # Price range analysis
        amounts = [t.amount for t in transactions if t.amount]
        if amounts:
            avg_amount = sum(amounts) / len(amounts)
            interests['price_ranges'] = [
                {'range': 'Budget', 'percentage': len([a for a in amounts if a < 500]) / len(amounts) * 100},
                {'range': 'Mid-range', 'percentage': len([a for a in amounts if 500 <= a <= 2000]) / len(amounts) * 100},
                {'range': 'Premium', 'percentage': len([a for a in amounts if a > 2000]) / len(amounts) * 100}
            ]
        
        return interests
    
    def get_personalized_recommendations(self, interests: Dict, offers: List[Dict]) -> List[Dict]:
        """Get personalized offers based on detected interests"""
        personalized_offers = []
        
        for offer in offers:
            score = self._calculate_match_score(offer, interests)
            if score > 0.3:  # Minimum match threshold
                personalized_offers.append({
                    **offer,
                    'match_score': score,
                    'relevance': 'High' if score > 0.7 else 'Medium'
                })
        
        return sorted(personalized_offers, key=lambda x: x['match_score'], reverse=True)[:10]
    
    def _calculate_match_score(self, offer: Dict, interests: Dict) -> float:
        """Calculate how well an offer matches user interests"""
        score = 0.0
        
        # Category matching
        offer_category = offer.get('category', '').lower()
        for category_info in interests.get('categories', []):
            if category_info['category'].lower() == offer_category:
                score += 0.4
                break
        
        # Brand matching (if offer title contains interested brands)
        offer_title = offer.get('title', '').lower()
        for brand_info in interests.get('brands', []):
            if brand_info['brand'].lower() in offer_title:
                score += 0.3
                break
        
        # Price range matching
        offer_price = offer.get('discounted_price') or offer.get('actual_price')
        if offer_price:
            for price_range in interests.get('price_ranges', []):
                range_name = price_range['range'].lower()
                if (range_name == 'budget' and offer_price < 500) or \
                   (range_name == 'mid-range' and 500 <= offer_price <= 2000) or \
                   (range_name == 'premium' and offer_price > 2000):
                    score += 0.3
                    break
        
        return min(score, 1.0)  # Cap at 1.0

    # New: build interests from persistent user events
    def detect_interests_from_events(self, events: List[UserEvent]) -> Dict[str, List]:
        interests = {
            'categories': [],
            'brands': [],
            'price_ranges': [],
            'shopping_patterns': [],
            # New: map of top-category -> list of subcategory scores
            'subcategories': {}
        }
        if not events:
            return interests

        # Enriched keyword maps (fast, no-ML) and simple NLP-ish pass for plural/variants
        category_map = {
            'electronics': ['phone', 'mobile', 'laptop', 'notebook', 'ultrabook', 'tv', 'television', 'headphone', 'earbud', 'earphone', 'camera', 'dslr', 'mirrorless', 'tablet', 'ipad', 'monitor', 'printer', 'router', 'smartwatch'],
            'fashion': ['shoe', 'sneaker', 'heel', 'shirt', 'tshirt', 't-shirt', 'dress', 'watch', 'jean', 'denim', 'saree', 'kurta', 'lehenga', 'hoodie', 'jacket', 'kurti', 'ethnic', 'bag', 'wallet'],
            'appliances': ['fridge', 'refrigerator', 'ac', 'air conditioner', 'washing machine', 'microwave', 'oven', 'mixer', 'grinder', 'geyser', 'water heater', 'dishwasher'],
            'home': ['sofa', 'bed', 'mattress', 'furniture', 'curtain', 'cookware', 'kitchen', 'pressure cooker', 'dinner set'],
            'beauty': ['lipstick', 'makeup', 'perfume', 'fragrance', 'cosmetic', 'moisturizer', 'shampoo', 'conditioner'],
            'sports': ['cricket', 'bat', 'football', 'yoga', 'dumbbell', 'treadmill', 'cycle', 'bicycle'],
            'grocery': ['grocery', 'atta', 'rice', 'dal', 'oil', 'snack', 'chocolate', 'beverage'],
            'baby': ['diaper', 'stroller', 'toy', 'onesie']
        }

        brand_keywords = {
            # Electronics
            'apple': ['iphone', 'macbook', 'ipad', 'apple', 'airpods'],
            'samsung': ['samsung', 'galaxy'],
            'oneplus': ['oneplus'],
            'xiaomi': ['mi', 'xiaomi', 'redmi'],
            'realme': ['realme'],
            'sony': ['sony', 'bravia', 'wh-'],
            'lg': ['lg'],
            'boat': ['boat', 'boAt'],
            'jbl': ['jbl'],
            'dell': ['dell', 'inspiron', 'xps'],
            'hp': ['hp', 'pavilion', 'omen'],
            'lenovo': ['lenovo', 'thinkpad', 'ideapad'],
            # Fashion
            'nike': ['nike', 'air max'],
            'adidas': ['adidas', 'ultraboost'],
            'puma': ['puma'],
            'zara': ['zara'],
            'h&m': ['h&m', 'hm'],
            'levis': ["levi's", 'levis'],
            'myntra': ['myntra'],  # retailer hint
            'ajio': ['ajio'],      # retailer hint
        }
        cat_counter = Counter()
        brand_counter = Counter()
        # subcategory counters grouped by top category
        subcat_counters: Dict[str, Counter] = {}

        def norm_tokens(s: str) -> str:
            t = (s or '').lower()
            # crude normalization of plurals and separators
            repl = {
                'shoes': 'shoe', 'sneakers': 'sneaker', 'jeans': 'jean', 'headphones': 'headphone', 'earbuds': 'earbud',
                'earphones': 'earphone', 't shirts': 't-shirt', 'tshirt': 't-shirt', 'air conditioners': 'air conditioner'
            }
            for a, b in repl.items():
                t = t.replace(a, b)
            return t

        # Define subcategory specs for richer insights (keywords are lowercase):
        SUBCATEGORY_SPEC = {
            'electronics': {
                'mobile phones': ['phone', 'mobile', 'iphone', 'galaxy', 'oneplus', 'redmi', 'xiaomi'] ,
                'laptops': ['laptop', 'notebook', 'ultrabook', 'macbook'],
                'television': ['tv', 'television', 'bravia'],
                'audio': ['headphone', 'earbud', 'earphone', 'earpods', 'airpods', 'jbl', 'boat', 'sony'],
                'cameras': ['camera', 'dslr', 'mirrorless'],
                'tablets': ['tablet', 'ipad'],
                'smartwatches': ['smartwatch', 'watch series'],
                'networking': ['router', 'wifi'],
                'printing': ['printer'],
                'monitors': ['monitor'],
            },
            'appliances': {
                'ac': ['ac', 'air conditioner'],
                'refrigerator': ['fridge', 'refrigerator'],
                'washing machine': ['washing machine'],
                'microwave': ['microwave', 'oven'],
                'geyser': ['geyser', 'water heater'],
                'dishwasher': ['dishwasher'],
            },
            'fashion': {
                'clothing': ['shirt', 'tshirt', 't-shirt', 'dress', 'jean', 'kurta', 'saree', 'hoodie', 'jacket', 'kurti', 'lehenga', 'top', 'trouser', 'shorts'],
                'footwear': ['shoe', 'sneaker', 'heel', 'sandals', 'flip flop', 'flip-flop'],
                'watches': ['watch'],
                'bags': ['bag', 'wallet', 'backpack', 'handbag'],
                'jewelry': ['necklace', 'earring', 'ring', 'bangle', 'bracelet'],
            },
            'grocery': {
                'staples': ['atta', 'rice', 'dal', 'wheat', 'flour', 'oil'],
                'snacks': ['snack', 'chips', 'chocolate', 'biscuit'],
                'beverages': ['beverage', 'juice', 'tea', 'coffee', 'soda', 'cola'],
            },
        }

        # Weight mapping by source + event_type for market-competitive signal blending
        SOURCE_WEIGHTS = {
            'gmail:purchase': 3.0,
            'gmail:email_offer': 1.6,
            'chrome:site_visit': 1.2,
            'chrome:google_search': 1.0,
            'in-app:product_search': 0.9,
            'in-app:product_compare': 1.1,
            'in-app:offer_check': 1.0,
            'in-app:offer_click': 1.3,
        }

        def event_weight(ev: UserEvent) -> float:
            # Recency decay buckets (simple, fast): recent activity weighs more
            now = datetime.utcnow()
            age_days = 0
            try:
                age_days = (now - (ev.ts or ev.created_at or now)).days
            except Exception:
                age_days = 0
            if age_days <= 7:
                recency_factor = 1.0
            elif age_days <= 30:
                recency_factor = 0.75
            elif age_days <= 90:
                recency_factor = 0.5
            else:
                recency_factor = 0.25
            # Normalize source so profile-specific sources like 'chrome:Default' map to base 'chrome'
            base_source = (ev.source or '').lower().split(':')[0]
            key = f"{base_source}:{(ev.event_type or '').lower()}"
            base = SOURCE_WEIGHTS.get(key, 0.6)  # modest default
            return base * recency_factor

        for ev in events:
            # Incorporate URL path tokens for stronger shopping intent signals (especially chrome history)
            path_tokens = []
            if ev.url and any(x in ev.url.lower() for x in ['amazon.', 'flipkart.com', 'myntra.com', 'ajio.com', 'croma.com', 'reliancedigital.in', 'tatacliq.com', 'jiomart.com', 'snapdeal.com']):
                try:
                    from urllib.parse import urlparse
                    pu = urlparse(ev.url)
                    parts = [p for p in pu.path.split('/') if p and not p.isdigit()]
                    # Split hyphen/underscore joined words, filter noise
                    for part in parts:
                        for token in re.split(r'[-_]', part):
                            token = token.strip().lower()
                            if 2 < len(token) < 32 and not token.isdigit():
                                path_tokens.append(token)
                except Exception:
                    pass
            raw = (ev.query or '') + ' ' + (ev.domain or '') + ' ' + ' '.join(path_tokens)
            t = norm_tokens(raw)
            w = event_weight(ev)

            # Domain-based hints
            d = (ev.domain or '').lower()
            if any(x in d for x in ['myntra.com', 'ajio.com']):
                cat_counter['fashion'] += w
            if any(x in d for x in ['croma.com', 'reliancedigital.in', 'flipkart.com', 'amazon.in']):
                cat_counter['electronics'] += w

            # brands
            for brand, kws in brand_keywords.items():
                if any(k in t for k in kws):
                    brand_counter[brand] += w
            # categories
            for cat, kws in category_map.items():
                if any(k in t for k in kws):
                    cat_counter[cat] += w
            # subcategories
            for top, subs in SUBCATEGORY_SPEC.items():
                for sub_name, kws in subs.items():
                    if any(k in t for k in kws):
                        subcat_counters.setdefault(top, Counter())[sub_name] += w
                        # Also bump top category to reflect this interest
                        cat_counter[top] += w

            # Optional lightweight NLP step on query text using existing NLPProcessor
            if ev.query:
                try:
                    cat = nlp_processor._suggest_category(ev.query)
                    if cat and isinstance(cat, str):
                        cat_counter[cat.lower()] += w
                except Exception:
                    # ignore NLP errors
                    pass

        interests['categories'] = [{'category': c, 'score': n} for c, n in cat_counter.most_common(8)]
        interests['brands'] = [{'brand': b, 'score': n} for b, n in brand_counter.most_common(5)]
        # Prepare subcategories output (top 5 per top-category)
        out_sub = {}
        for top, ctr in subcat_counters.items():
            out_sub[top] = [{'name': name, 'score': score} for name, score in ctr.most_common(5)]
        interests['subcategories'] = out_sub
        return interests

    def merge_interests(self, a: Dict, b: Dict) -> Dict:
        """Merge two interests dicts by summing scores/amounts and keeping top items."""
        out = {
            'categories': [],
            'brands': [],
            'price_ranges': [],
            'shopping_patterns': [],
            'subcategories': {}
        }
        def merge_list(key, name, value):
            acc = Counter()
            for item in a.get(key, []) + b.get(key, []):
                acc[item[name].lower()] += item.get(value, item.get('total_spent', 1))
            if key == 'categories':
                out[key] = [{name: k, 'score': v} for k, v in acc.most_common(5)]
            elif key == 'brands':
                out[key] = [{name: k, 'score': v} for k, v in acc.most_common(5)]
        merge_list('categories', 'category', 'score')
        merge_list('brands', 'brand', 'score')
        # price_ranges: prefer from transactions for now
        out['price_ranges'] = a.get('price_ranges', []) or b.get('price_ranges', [])
        # Merge subcategories per top-category
        sub_a = a.get('subcategories', {}) or {}
        sub_b = b.get('subcategories', {}) or {}
        merged_sub: Dict[str, Counter] = {}
        for top, items in sub_a.items():
            c = merged_sub.setdefault(top, Counter())
            for it in items:
                c[it.get('name','').lower()] += it.get('score', 1)
        for top, items in sub_b.items():
            c = merged_sub.setdefault(top, Counter())
            for it in items:
                c[it.get('name','').lower()] += it.get('score', 1)
        out['subcategories'] = { top: [{ 'name': name, 'score': score } for name, score in ctr.most_common(5)] for top, ctr in merged_sub.items() }
        return out

# Singleton instance
interest_detector = InterestDetector()