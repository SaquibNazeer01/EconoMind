"""Enhanced email parser with direct ecommerce integration"""
from typing import Dict, List, Optional
import re
import email
from datetime import datetime
from email.header import decode_header
from bs4 import BeautifulSoup
import urllib.parse
import html
from .email_parser import EmailParser
from ..services.ecommerce_service import ecommerce_service

class EnhancedEmailParserV2(EmailParser):
    """Enhanced email parser with direct ecommerce integration and improved product link detection"""
    
    def __init__(self):
        super().__init__()
    
    def _extract_product_details_from_email(self, body: str, vendor: str) -> List[Dict]:
        """Extract product details with enhanced link detection"""
        products = []
        
        # Clean and decode HTML content
        try:
            clean_body = html.unescape(body)
            clean_body = re.sub(r'\s+', ' ', clean_body)
            soup = BeautifulSoup(clean_body, 'html.parser')
        except:
            clean_body = body
            soup = None
        
        # First try to extract from HTML structure
        if soup:
            html_products = self._extract_products_from_html(soup, vendor)
            products.extend(html_products)
        
        # If no products found, try text-based extraction
        if not products:
            text_products = self._extract_products_from_text(clean_body, vendor)
            products.extend(text_products)
        
        # Enhance each product with direct API lookup
        enhanced_products = []
        for product in products:
            try:
                # Get product details from ecommerce service
                api_details = ecommerce_service.search_product(product['name'], vendor)
                
                if api_details and api_details.get('url'):
                    product.update({
                        'product_link': api_details['url'],
                        'name': api_details.get('title', product['name']),  # Use more accurate name
                        'link_confidence': api_details.get('confidence', 'medium'),
                        'link_source': 'api'
                    })
                else:
                    # Fallback to search link
                    product.update({
                        'product_link': self._generate_search_link(product['name'], vendor),
                        'link_confidence': 'search_only',
                        'link_source': 'search'
                    })
                
                enhanced_products.append(product)
                
            except Exception as e:
                print(f"Error enhancing product {product['name']}: {e}")
                # Add product with fallback link
                search_query = urllib.parse.quote_plus(f"{vendor} {product['name']}")
                product.update({
                    'product_link': f"https://www.google.com/search?q={search_query}",
                    'link_confidence': 'fallback',
                    'link_source': 'google'
                })
                enhanced_products.append(product)
        
        return enhanced_products
    
    def _extract_products_from_html(self, soup: BeautifulSoup, vendor: str) -> List[Dict]:
        """Extract products from HTML structure with improved pattern matching"""
        products = []
        
        # Vendor-specific patterns
        patterns = {
            'amazon': {
                'containers': [
                    {'class': ['a-box-group', 'sc-list-item', 'a-fixed-left-grid']},
                    {'data-component-type': 's-search-result'}
                ],
                'title': [
                    {'class': ['a-text-normal', 'product-title']},
                    {'id': 'productTitle'},
                    {'class': 'item-title'}
                ],
                'price': [
                    {'class': ['a-price-whole', 'a-color-price']},
                    {'class': 'item-price'}
                ],
                'quantity': [
                    {'class': ['quantity', 'item-quantity']},
                    {'id': 'quantity'}
                ]
            },
            'flipkart': {
                'containers': [
                    {'class': ['_1AtVbE', '_1fr5t', '_2o7WAb']},
                    {'class': 'order-item'}
                ],
                'title': [
                    {'class': ['_4rR01T', 's1Q9rs', '_2Kn22P']},
                    {'class': 'product-title'}
                ],
                'price': [
                    {'class': ['_30jeq3', '_1_WHN1']},
                    {'class': 'product-price'}
                ],
                'quantity': [
                    {'class': 'quantity'},
                    {'class': 'item-qty'}
                ]
            }
        }
        
        default_patterns = {
            'containers': [
                {'class': ['order-item', 'product-item', 'cart-item']},
                {'class': ['item-container', 'product-container']}
            ],
            'title': [
                {'class': ['product-name', 'item-name', 'title']},
                {'class': 'name'}
            ],
            'price': [
                {'class': ['price', 'amount', 'product-price']},
                {'class': 'item-price'}
            ],
            'quantity': [
                {'class': ['quantity', 'qty', 'item-quantity']},
                {'class': 'count'}
            ]
        }
        
        vendor_patterns = patterns.get(vendor, default_patterns)
        
        # Find all potential product containers
        containers = []
        for container_pattern in vendor_patterns['containers']:
            containers.extend(soup.find_all(['div', 'li', 'tr', 'article'], attrs=container_pattern))
        
        for container in containers:
            try:
                # Extract product details using vendor-specific patterns
                product_data = {}
                
                # Find title
                for title_pattern in vendor_patterns['title']:
                    title_elem = container.find(['h1', 'h2', 'h3', 'span', 'a', 'div'], attrs=title_pattern)
                    if title_elem:
                        product_data['name'] = title_elem.get_text().strip()
                        # Check if title element is also a link
                        if title_elem.name == 'a' and 'href' in title_elem.attrs:
                            product_data['html_product_link'] = title_elem['href']
                        break
                
                # Find price
                for price_pattern in vendor_patterns['price']:
                    price_elem = container.find(['span', 'div'], attrs=price_pattern)
                    if price_elem:
                        price_text = price_elem.get_text().strip()
                        product_data['price'] = self._normalize_price(price_text)
                        break
                
                # Find quantity
                product_data['quantity'] = 1  # Default quantity
                for qty_pattern in vendor_patterns['quantity']:
                    qty_elem = container.find(['span', 'div', 'select'], attrs=qty_pattern)
                    if qty_elem:
                        qty_text = qty_elem.get_text().strip()
                        qty_match = re.search(r'(\d+)', qty_text)
                        if qty_match:
                            product_data['quantity'] = int(qty_match.group(1))
                        break
                
                # Look for product link if not found through title
                if 'html_product_link' not in product_data:
                    link = container.find('a', href=True)
                    if link:
                        product_data['html_product_link'] = link['href']
                
                # Clean and normalize product link
                if 'html_product_link' in product_data:
                    url = product_data['html_product_link']
                    if not url.startswith('http'):
                        if vendor == 'amazon':
                            url = f"https://www.amazon.in{url}"
                        elif vendor == 'flipkart':
                            url = f"https://www.flipkart.com{url}"
                    # Clean tracking parameters
                    url = re.sub(r'[?&](ref|lid|otracker)=.*?(&|$)', '', url)
                    product_data['html_product_link'] = url
                
                # Add product if we have required fields
                if 'name' in product_data and 'price' in product_data and product_data['price'] is not None:
                    product_data['source'] = 'html'
                    products.append(product_data)
            
            except Exception as e:
                print(f"Error extracting product from HTML container: {e}")
                continue
        
        return products
    
    def _extract_products_from_text(self, text: str, vendor: str) -> List[Dict]:
        """Extract products from text content"""
        products = []
        
        # Enhanced patterns for different vendors
        vendor_patterns = {
            'amazon': [
                r'Item:\s*(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Qty:?\s*(\d+)\))?',
                r'Product:\s*(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Quantity:?\s*(\d+)\))?',
                r'(.+?)\s+-\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Qty:?\s*(\d+)\))?'
            ],
            'flipkart': [
                r'Product:\s*(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Quantity:?\s*(\d+)\))?',
                r'Item:\s*(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Qty:?\s*(\d+)\))?',
                r'(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Quantity:?\s*(\d+)\))?'
            ]
        }
        
        patterns = vendor_patterns.get(vendor, [r'(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Qty:?\s*(\d+)\))?'])
        
        for pattern in patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                try:
                    name = match.group(1).strip()
                    name = re.sub(r'^\s*[-–—:\*]\s*', '', name)
                    name = re.sub(r'\s+', ' ', name)
                    
                    price = float(match.group(2).replace(',', ''))
                    quantity = int(match.group(3)) if match.lastindex >= 3 and match.group(3) else 1
                    
                    products.append({
                        'name': name,
                        'price': price,
                        'quantity': quantity,
                        'source': 'text'
                    })
                    
                except (ValueError, IndexError) as e:
                    print(f"Error extracting product from text: {e}")
                    continue
        
        return products

# Additional helper methods
    def _enrich_product_details(self, product: Dict, vendor: str) -> Dict:
        """Enrich product details with additional information"""
        # If we already have a product link, try to get more details
        if product.get('html_product_link'):
            enhanced = product.copy()
            # Clean any tracking parameters from URL
            clean_url = re.sub(r'[?&](ref|lid|otracker)=.*?(&|$)', '', product['html_product_link'])
            enhanced['product_link'] = clean_url
            enhanced['link_source'] = 'html'
            enhanced['link_confidence'] = 'high'
            return enhanced
            
        # Try to find product through ecommerce service
        api_details = ecommerce_service.search_product(product['name'], vendor)
        if api_details:
            enhanced = product.copy()
            enhanced['product_link'] = api_details['url']
            enhanced['name'] = api_details.get('title', product['name'])
            enhanced['link_confidence'] = api_details.get('confidence', 'medium')
            enhanced['link_source'] = 'api'
            
            # Add additional details if available
            if 'match_score' in api_details:
                enhanced['match_score'] = api_details['match_score']
            return enhanced
            
        # Fallback to search link
        enhanced = product.copy()
        search_query = urllib.parse.quote_plus(f"{vendor} {product['name']}")
        enhanced['product_link'] = f"https://www.google.com/search?q={search_query}"
        enhanced['link_confidence'] = 'fallback'
        enhanced['link_source'] = 'google'
        return enhanced
    
    def _normalize_price(self, price_str: str) -> Optional[float]:
        """Convert price string to float"""
        try:
            # Remove currency symbols and commas
            clean = re.sub(r'[₹,]', '', price_str)
            # Extract first number
            match = re.search(r'\d+\.?\d*', clean)
            if match:
                return float(match.group())
        except:
            pass
        return None

# Replace the original singleton instance
email_parser = EnhancedEmailParserV2()