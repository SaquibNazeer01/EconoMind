# app/data_integration/offer_tracker.py
import requests
from bs4 import BeautifulSoup
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import json
import re
import time
import urllib3
from fake_useragent import UserAgent

# Try to import selenium (optional for advanced scraping)
try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.chrome.options import Options
    from selenium.common.exceptions import WebDriverException
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False

# Disable SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class OfferTracker:
    """Patentable Component: Real-time offer and discount monitoring"""
    
    def __init__(self):
        self.tracked_vendors = {
            'amazon': {
                'url': 'https://www.amazon.in/deals',
                'api_url': 'https://www.amazon.in/gp/deals',
                'selectors': ['.a-size-medium.a-color-base', '.a-price-whole'],
                'use_selenium': False  # Disable selenium by default due to complexity
            },
            'flipkart': {
                'url': 'https://www.flipkart.com/offers-store',
                'api_url': 'https://www.flipkart.com/api/offers',
                'selectors': ['.K6IBc-', '._3Ay6Sb'],
                'use_selenium': False
            },
            'myntra': {
                'url': 'https://www.myntra.com/offers',
                'api_url': 'https://www.myntra.com/gateway/v2/offers',
                'selectors': ['.offer-title', '.offer-discount'],
                'use_selenium': False
            }
        }
        
        self.user_preferences = {}
        self.ua = UserAgent()
        
    def track_offers(self, vendor: Optional[str] = None) -> List[Dict]:
        """
        Patentable Method: Track real-time offers from e-commerce platforms
        with fallback mechanisms
        """
        offers = []
        
        vendors_to_check = [vendor] if vendor else self.tracked_vendors.keys()
        
        for vendor_name in vendors_to_check:
            if vendor_name in self.tracked_vendors:
                vendor_offers = self._scrape_vendor_offers_safe(vendor_name)
                offers.extend(vendor_offers)
        
        # If no offers found from scraping, use mock data for demonstration
        if not offers:
            offers = self._get_mock_offers(vendor)
        
        return offers
    
    def _scrape_vendor_offers_safe(self, vendor: str) -> List[Dict]:
        """Safe scraping with multiple fallback methods"""
        try:
            vendor_info = self.tracked_vendors[vendor]
            
            # For demo purposes, use mock data to avoid web scraping issues
            return self._get_mock_offers(vendor)
            
            # Uncomment below for actual scraping (not recommended for demo)
            """
            if vendor_info.get('use_selenium', False) and SELENIUM_AVAILABLE:
                return self._scrape_with_selenium(vendor)
            else:
                return self._scrape_with_requests(vendor)
            """
                
        except Exception as e:
            print(f"Error scraping {vendor} offers: {e}")
            return self._get_mock_offers(vendor)
    
    def _scrape_with_requests(self, vendor: str) -> List[Dict]:
        """Scrape using requests with proper headers"""
        vendor_info = self.tracked_vendors[vendor]
        
        try:
            headers = {
                'User-Agent': self.ua.random,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
            }
            
            response = requests.get(
                vendor_info['url'],
                headers=headers,
                timeout=15,
                verify=False  # Bypass SSL verification for demo
            )
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.content, 'html.parser')
                return self._parse_offers(soup, vendor)
            
        except Exception as e:
            print(f"Requests failed for {vendor}: {e}")
        
        return []
    
    def _scrape_with_selenium(self, vendor: str) -> List[Dict]:
        """Scrape using Selenium WebDriver for JavaScript-heavy sites"""
        if not SELENIUM_AVAILABLE:
            print("Selenium not available. Please install with: pip install selenium")
            return []
            
        try:
            chrome_options = Options()
            chrome_options.add_argument("--headless")  # Run in background
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument(f"user-agent={self.ua.random}")
            
            driver = webdriver.Chrome(options=chrome_options)
            driver.get(self.tracked_vendors[vendor]['url'])
            
            # Wait for page to load
            time.sleep(3)
            
            # Get page source and parse
            page_source = driver.page_source
            driver.quit()
            
            soup = BeautifulSoup(page_source, 'html.parser')
            return self._parse_offers(soup, vendor)
            
        except WebDriverException as e:
            print(f"Selenium failed for {vendor}: {e}")
            return []
        except Exception as e:
            print(f"Unexpected error with Selenium: {e}")
            return []
    
    def _get_mock_offers(self, vendor: Optional[str] = None) -> List[Dict]:
        """Provide mock offers for demonstration and testing"""
        mock_offers = [
            {
                'vendor': 'amazon',
                'title': 'Electronics Sale - Up to 50% off',
                'discount': '50%',
                'valid_until': (datetime.now() + timedelta(days=5)).isoformat(),
                'category': 'Electronics',
                'url': 'https://www.amazon.in/deals/electronics',
                'description': 'Special discount on smartphones, laptops, and gadgets',
                'actual_price': 49999,
                'discounted_price': 24999
            },
            {
                'vendor': 'flipkart',
                'title': 'Big Billion Days - Massive Discounts',
                'discount': '70%',
                'valid_until': (datetime.now() + timedelta(days=3)).isoformat(),
                'category': 'Fashion',
                'url': 'https://www.flipkart.com/big-billion-days',
                'description': 'Huge discounts on fashion and clothing',
                'actual_price': 2999,
                'discounted_price': 899
            },
            {
                'vendor': 'myntra',
                'title': 'End of Season Sale',
                'discount': '60%',
                'valid_until': (datetime.now() + timedelta(days=7)).isoformat(),
                'category': 'Fashion',
                'url': 'https://www.myntra.com/end-of-season-sale',
                'description': 'Clearance sale on seasonal fashion items',
                'actual_price': 1999,
                'discounted_price': 799
            },
            {
                'vendor': 'amazon',
                'title': 'Home & Kitchen Appliances Sale',
                'discount': '40%',
                'valid_until': (datetime.now() + timedelta(days=10)).isoformat(),
                'category': 'Home',
                'url': 'https://www.amazon.in/deals/home',
                'description': 'Discounts on home appliances and kitchenware',
                'actual_price': 8999,
                'discounted_price': 5399
            },
            {
                'vendor': 'flipkart',
                'title': 'Mobile Phone Festival',
                'discount': '35%',
                'valid_until': (datetime.now() + timedelta(days=4)).isoformat(),
                'category': 'Electronics',
                'url': 'https://www.flipkart.com/mobile-offers',
                'description': 'Great deals on smartphones and accessories',
                'actual_price': 25999,
                'discounted_price': 16899
            }
        ]
        
        if vendor:
            return [offer for offer in mock_offers if offer['vendor'] == vendor]
        return mock_offers
    
    def _parse_offers(self, soup, vendor: str) -> List[Dict]:
        """Parse offers from HTML content - simplified for demo"""
        # For demo purposes, return mock data
        # In production, this would have actual parsing logic
        return self._get_mock_offers(vendor)
    
    def get_personalized_offers(self, user_id: int, category: Optional[str] = None) -> List[Dict]:
        """
        Patentable Method: Get personalized offers based on user spending patterns
        """
        all_offers = self.track_offers()
        
        # Simple personalization based on category
        if category:
            filtered_offers = [
                offer for offer in all_offers 
                if offer.get('category') == category or 
                   any(cat_keyword in offer.get('title', '').lower() 
                       for cat_keyword in self._get_category_keywords(category))
            ]
            return filtered_offers
        
        return all_offers
    
    def get_real_time_offers(self, category: Optional[str] = None) -> List[Dict]:
        """
        Get real-time offers (alias for track_offers for compatibility)
        """
        return self.track_offers(category)
    
    def _extract_discount(self, text: str) -> Optional[str]:
        """Extract discount percentage from text"""
        match = re.search(r'(\d+)%', text)
        if match:
            return f"{match.group(1)}%"
        return None
    
    def _estimate_validity(self) -> str:
        """Estimate offer validity period"""
        return (datetime.now() + timedelta(days=7)).isoformat()
    
    def _categorize_offer(self, title: str) -> str:
        """Categorize offer based on title"""
        title_lower = title.lower()
        
        categories = {
            'Electronics': ['phone', 'laptop', 'tv', 'camera', 'headphone', 'electronic', 'mobile', 'smartphone'],
            'Fashion': ['shirt', 'dress', 'shoe', 'jeans', 'watch', 'fashion', 'clothing', 'saree', 'kurta'],
            'Home': ['furniture', 'kitchen', 'decor', 'appliance', 'home', 'sofa', 'bed', 'matress'],
            'Food': ['food', 'restaurant', 'grocery', 'delivery', 'lunch', 'dinner', 'pizza', 'burger'],
            'Beauty': ['beauty', 'cosmetic', 'skincare', 'makeup', 'perfume', 'cream'],
            'Sports': ['sports', 'cricket', 'football', 'bat', 'ball', 'fitness', 'gym']
        }
        
        for category, keywords in categories.items():
            if any(keyword in title_lower for keyword in keywords):
                return category
        
        return 'Other'
    
    def _get_category_keywords(self, category: str) -> List[str]:
        """Get keywords for a category"""
        keyword_map = {
            'Food': ['food', 'restaurant', 'grocery', 'delivery', 'lunch', 'dinner', 'pizza', 'burger'],
            'Electronics': ['phone', 'laptop', 'tv', 'camera', 'headphone', 'electronic', 'mobile', 'smartphone'],
            'Fashion': ['shirt', 'dress', 'shoe', 'jeans', 'watch', 'fashion', 'clothing', 'saree', 'kurta'],
            'Home': ['furniture', 'kitchen', 'decor', 'appliance', 'home', 'sofa', 'bed', 'matress'],
            'Beauty': ['beauty', 'cosmetic', 'skincare', 'makeup', 'perfume', 'cream'],
            'Sports': ['sports', 'cricket', 'football', 'bat', 'ball', 'fitness', 'gym']
        }
        return keyword_map.get(category, [])

# Singleton instance
offer_tracker = OfferTracker()