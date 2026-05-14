"""Service for generating product search links"""
import urllib.parse
from typing import Dict, Optional

class ProductSearchService:
    """Service for generating product search links"""
    
    def __init__(self):
        self.vendor_search_urls = {
            'amazon': {
                'base_url': 'https://www.amazon.in/s',
                'params': {
                    'k': None,  # search term
                    'ref': 'nb_sb_noss_2'
                }
            },
            'flipkart': {
                'base_url': 'https://www.flipkart.com/search',
                'params': {
                    'q': None,  # search term
                    'otracker': 'search'
                }
            },
            'myntra': {
                'base_url': 'https://www.myntra.com/search',
                'params': {'q': None}  # search term
            },
            'ajio': {
                'base_url': 'https://www.ajio.com/search',
                'params': {'text': None}  # search term
            },
            'nykaa': {
                'base_url': 'https://www.nykaa.com/search/result/',
                'params': {'q': None}  # search term
            }
        }
    
    def generate_search_link(self, product_name: str, vendor: str) -> Optional[str]:
        """Generate a search URL for the product on the specified vendor's site"""
        if not product_name or not vendor:
            return None
            
        vendor_config = self.vendor_search_urls.get(vendor.lower())
        if not vendor_config:
            # Fallback to Google search
            return self._generate_google_search(product_name, vendor)
            
        # Clean the product name
        clean_name = self._clean_product_name(product_name)
        
        # Update search parameters
        params = vendor_config['params'].copy()
        param_key = next(key for key in params.keys())  # Get the search parameter key
        params[param_key] = clean_name
        
        # Build the URL
        query_string = urllib.parse.urlencode(params)
        return f"{vendor_config['base_url']}?{query_string}"
    
    def _generate_google_search(self, product_name: str, vendor: str) -> str:
        """Generate a Google search URL for the product"""
        search_query = f"{vendor} {product_name}"
        return f"https://www.google.com/search?q={urllib.parse.quote_plus(search_query)}"
    
    def _clean_product_name(self, name: str) -> str:
        """Clean product name for search"""
        # Remove special characters but keep spaces
        import re
        clean = re.sub(r'[^\w\s-]', ' ', name)
        # Remove extra spaces
        clean = re.sub(r'\s+', ' ', clean)
        return clean.strip()

# Create singleton instance
product_search = ProductSearchService()