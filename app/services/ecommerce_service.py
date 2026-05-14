"""Ecommerce API integration for product link resolution"""
import os
import requests
from typing import Optional, Dict, List
import re
from bs4 import BeautifulSoup
import json
from .ecommerce_config import CUSTOM_ECOMMERCE_CONFIG

class EcommerceService:
    """Service for direct ecommerce store integration"""
    
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Cache-Control': 'max-age=0',
            'TE': 'Trailers'
        }
        # Create a session for persistent cookies
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        self.vendor_apis = {
            'amazon': {
                'base_url': 'https://www.amazon.in',
                'search_path': '/s',
                'product_path': '/dp/'
            },
            'flipkart': {
                'base_url': 'https://www.flipkart.com',
                'search_path': '/search',
                'product_path': '/p/'
            }
        }
        self.custom_vendor_apis = CUSTOM_ECOMMERCE_CONFIG

    def register_custom_platform(self, platform_id: str, config: dict):
        """Register a custom e-commerce platform."""
        self.custom_vendor_apis[platform_id] = config
    
    def search_product(self, product_name: str, vendor: str) -> Optional[Dict]:
        """Search for product in vendor's store"""
        try:
            if vendor in self.custom_vendor_apis:
                custom_api = self.custom_vendor_apis[vendor]
                if custom_api.get('fetch_orders_func') and custom_api.get('parse_orders_func'):
                    raw_data = custom_api['fetch_orders_func'](product_name, custom_api)
                    return custom_api['parse_orders_func'](raw_data, custom_api)

            if vendor not in self.vendor_apis:
                return None
                
            api = self.vendor_apis[vendor]
            
            # First try exact product search
            exact_result = self._search_exact_product(product_name, vendor, api)
            if exact_result:
                return exact_result
            
            # Fallback to fuzzy search
            fuzzy_result = self._search_fuzzy(product_name, vendor, api)
            if fuzzy_result:
                return fuzzy_result
                
        except Exception as e:
            print(f"Error searching product {product_name} on {vendor}: {e}")
        
        return None
    
    def _search_exact_product(self, product_name: str, vendor: str, api: Dict) -> Optional[Dict]:
        """Try to find exact product match"""
        try:
            # Clean product name
            clean_name = re.sub(r'[^\w\s]', ' ', product_name).strip()
            
            if vendor == 'amazon':
                return self._search_amazon_exact(clean_name, api)
            elif vendor == 'flipkart':
                return self._search_flipkart_exact(clean_name, api)
                
        except Exception as e:
            print(f"Error in exact search for {product_name}: {e}")
        
        return None
    
    def _search_fuzzy(self, product_name: str, vendor: str, api: Dict) -> Optional[Dict]:
        """Perform fuzzy search for product"""
        try:
            # Extract key terms
            terms = set(re.findall(r'\w+', product_name.lower()))
            brand_terms = self._extract_brand_terms(product_name)
            
            if vendor == 'amazon':
                return self._search_amazon_fuzzy(terms, brand_terms, api)
            elif vendor == 'flipkart':
                return self._search_flipkart_fuzzy(terms, brand_terms, api)
                
        except Exception as e:
            print(f"Error in fuzzy search for {product_name}: {e}")
        
        return None
    
    def _search_amazon_exact(self, product_name: str, api: Dict) -> Optional[Dict]:
        """Search Amazon using exact product name"""
        try:
            params = {
                'k': product_name,
                'ref': 'nb_sb_noss_2'
            }
            
            response = requests.get(
                f"{api['base_url']}{api['search_path']}", 
                params=params,
                headers=self.headers
            )
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Look for product cards
                products = soup.find_all('div', {'data-asin': True})
                
                for product in products:
                    title_elem = product.find('span', {'class': 'a-text-normal'})
                    if title_elem and self._is_title_match(title_elem.text.strip(), product_name):
                        link = product.find('a', {'class': 'a-link-normal s-no-outline'})
                        if link and 'href' in link.attrs:
                            product_url = f"{api['base_url']}{link['href']}"
                            # Clean URL
                            product_url = re.sub(r'/ref=.*$', '', product_url)
                            
                            return {
                                'title': title_elem.text.strip(),
                                'url': product_url,
                                'confidence': 'high' if product_name.lower() in title_elem.text.lower() else 'medium'
                            }
                            
        except Exception as e:
            print(f"Error searching Amazon: {e}")
        
        return None
    
    def _search_flipkart_exact(self, product_name: str, api: Dict) -> Optional[Dict]:
        """Search Flipkart using exact product name"""
        try:
            params = {
                'q': product_name,
                'otracker': 'search'
            }
            
            response = requests.get(
                f"{api['base_url']}{api['search_path']}", 
                params=params,
                headers=self.headers
            )
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Look for product cards
                products = soup.find_all('div', {'class': '_1AtVbE'})
                
                for product in products:
                    title_elem = product.find('div', {'class': '_4rR01T'})
                    if not title_elem:
                        title_elem = product.find('a', {'class': 's1Q9rs'})
                        
                    if title_elem and self._is_title_match(title_elem.text.strip(), product_name):
                        link = product.find('a', {'class': '_1fQZEK'})
                        if not link:
                            link = product.find('a', {'class': 's1Q9rs'})
                            
                        if link and 'href' in link.attrs:
                            product_url = f"{api['base_url']}{link['href']}"
                            # Clean URL
                            product_url = re.sub(r'\?.*$', '', product_url)
                            
                            return {
                                'title': title_elem.text.strip(),
                                'url': product_url,
                                'confidence': 'high' if product_name.lower() in title_elem.text.lower() else 'medium'
                            }
                            
        except Exception as e:
            print(f"Error searching Flipkart: {e}")
        
        return None
    
    def _search_amazon_fuzzy(self, terms: set, brand_terms: set, api: Dict) -> Optional[Dict]:
        """Perform fuzzy search on Amazon"""
        try:
            # Combine brand and key terms for search
            search_terms = ' '.join(brand_terms | terms)
            
            params = {
                'k': search_terms,
                'ref': 'nb_sb_noss_2'
            }
            
            response = requests.get(
                f"{api['base_url']}{api['search_path']}", 
                params=params,
                headers=self.headers
            )
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                products = soup.find_all('div', {'data-asin': True})
                
                best_match = None
                highest_score = 0
                
                for product in products:
                    title_elem = product.find('span', {'class': 'a-text-normal'})
                    if title_elem:
                        title = title_elem.text.strip()
                        score = self._calculate_match_score(title, terms, brand_terms)
                        
                        if score > highest_score:
                            link = product.find('a', {'class': 'a-link-normal s-no-outline'})
                            if link and 'href' in link.attrs:
                                product_url = f"{api['base_url']}{link['href']}"
                                product_url = re.sub(r'/ref=.*$', '', product_url)
                                
                                best_match = {
                                    'title': title,
                                    'url': product_url,
                                    'confidence': 'medium' if score > 0.7 else 'low',
                                    'match_score': score
                                }
                                highest_score = score
                
                return best_match
                
        except Exception as e:
            print(f"Error in Amazon fuzzy search: {e}")
        
        return None
    
    def _search_flipkart_fuzzy(self, terms: set, brand_terms: set, api: Dict) -> Optional[Dict]:
        """Perform fuzzy search on Flipkart"""
        try:
            search_terms = ' '.join(brand_terms | terms)
            
            params = {
                'q': search_terms,
                'otracker': 'search'
            }
            
            response = requests.get(
                f"{api['base_url']}{api['search_path']}", 
                params=params,
                headers=self.headers
            )
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                products = soup.find_all('div', {'class': '_1AtVbE'})
                
                best_match = None
                highest_score = 0
                
                for product in products:
                    title_elem = product.find('div', {'class': '_4rR01T'})
                    if not title_elem:
                        title_elem = product.find('a', {'class': 's1Q9rs'})
                        
                    if title_elem:
                        title = title_elem.text.strip()
                        score = self._calculate_match_score(title, terms, brand_terms)
                        
                        if score > highest_score:
                            link = product.find('a', {'class': '_1fQZEK'})
                            if not link:
                                link = product.find('a', {'class': 's1Q9rs'})
                                
                            if link and 'href' in link.attrs:
                                product_url = f"{api['base_url']}{link['href']}"
                                product_url = re.sub(r'\?.*$', '', product_url)
                                
                                best_match = {
                                    'title': title,
                                    'url': product_url,
                                    'confidence': 'medium' if score > 0.7 else 'low',
                                    'match_score': score
                                }
                                highest_score = score
                
                return best_match
                
        except Exception as e:
            print(f"Error in Flipkart fuzzy search: {e}")
        
        return None
    
    def _is_title_match(self, title: str, product_name: str) -> bool:
        """Check if title matches product name"""
        title_terms = set(re.findall(r'\w+', title.lower()))
        product_terms = set(re.findall(r'\w+', product_name.lower()))
        
        # Check if all product terms are in title
        return product_terms.issubset(title_terms)
    
    def _calculate_match_score(self, title: str, terms: set, brand_terms: set) -> float:
        """Calculate how well title matches search terms"""
        title_terms = set(re.findall(r'\w+', title.lower()))
        
        # Calculate term overlap
        common_terms = terms & title_terms
        common_brand_terms = brand_terms & title_terms
        
        # Weight brand terms higher
        score = (len(common_terms) / len(terms)) * 0.6
        if brand_terms:
            score += (len(common_brand_terms) / len(brand_terms)) * 0.4
            
        return score
    
    def _extract_brand_terms(self, product_name: str) -> set:
        """Extract potential brand names from product name"""
        # Common Indian and international brands
        known_brands = {
            'samsung', 'apple', 'mi', 'redmi', 'oneplus', 'nokia', 'lg', 'sony', 
            'hp', 'dell', 'lenovo', 'asus', 'acer', 'boat', 'noise', 'fire-boltt',
            'titan', 'fastrack', 'peter england', 'van heusen', 'allen solly',
            'levis', 'nike', 'adidas', 'puma', 'reebok', 'skechers'
        }
        
        terms = set(re.findall(r'\w+', product_name.lower()))
        return terms & known_brands

# Singleton instance
ecommerce_service = EcommerceService()