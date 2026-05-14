"""Test for product link fetching using direct search"""
import sys
import os
import re
import json
import requests
from bs4 import BeautifulSoup
from typing import Optional, Dict

def search_amazon_product(product_name: str) -> Optional[Dict]:
    """Search for a product on Amazon.in"""
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive'
    }
    
    session = requests.Session()
    session.headers.update(headers)
    
    try:
        # Search for the product
        search_url = f"https://www.amazon.in/s?k={'+'.join(product_name.split())}"
        response = session.get(search_url, timeout=10)
        
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Find all search result containers
            results = soup.find_all('div', {'data-asin': True})
            
            for result in results:
                # Find product title
                title_elem = result.find('span', {'class': 'a-text-normal'})
                if not title_elem:
                    continue
                    
                title = title_elem.text.strip()
                
                # Check if title matches our search
                if not is_title_match(title, product_name):
                    continue
                
                # Find product link
                link = result.find('a', {'class': 'a-link-normal s-no-outline'})
                if not link or 'href' not in link.attrs:
                    continue
                    
                url = f"https://www.amazon.in{link['href']}"
                url = clean_amazon_url(url)
                
                # Find price
                price_elem = result.find('span', {'class': 'a-price-whole'})
                price = price_elem.text.strip() if price_elem else None
                
                return {
                    'title': title,
                    'url': url,
                    'price': price,
                    'confidence': 'high' if is_exact_match(title, product_name) else 'medium'
                }
                
    except Exception as e:
        print(f"Error searching Amazon: {e}")
    
    return None

def search_flipkart_product(product_name: str) -> Optional[Dict]:
    """Search for a product on Flipkart"""
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive'
    }
    
    session = requests.Session()
    session.headers.update(headers)
    
    try:
        # Search for the product
        search_url = f"https://www.flipkart.com/search?q={'+'.join(product_name.split())}"
        response = session.get(search_url, timeout=10)
        
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Find all product containers
            results = soup.find_all('div', {'class': '_1AtVbE'})
            
            for result in results:
                # Find product title
                title_elem = result.find('div', {'class': '_4rR01T'})
                if not title_elem:
                    title_elem = result.find('a', {'class': 's1Q9rs'})
                
                if not title_elem:
                    continue
                    
                title = title_elem.text.strip()
                
                # Check if title matches our search
                if not is_title_match(title, product_name):
                    continue
                
                # Find product link
                link = result.find('a', {'class': '_1fQZEK'})
                if not link:
                    link = result.find('a', {'class': 's1Q9rs'})
                    
                if not link or 'href' not in link.attrs:
                    continue
                    
                url = f"https://www.flipkart.com{link['href']}"
                url = clean_flipkart_url(url)
                
                # Find price
                price_elem = result.find('div', {'class': '_30jeq3'})
                price = price_elem.text.strip() if price_elem else None
                
                return {
                    'title': title,
                    'url': url,
                    'price': price,
                    'confidence': 'high' if is_exact_match(title, product_name) else 'medium'
                }
                
    except Exception as e:
        print(f"Error searching Flipkart: {e}")
    
    return None

def clean_amazon_url(url: str) -> str:
    """Clean Amazon product URL by removing tracking parameters"""
    # Keep only the essential parts of the URL
    if '/dp/' in url:
        base = url.split('/dp/')[0]
        product_id = url.split('/dp/')[1].split('/')[0]
        return f"{base}/dp/{product_id}"
    elif '/gp/product/' in url:
        base = url.split('/gp/product/')[0]
        product_id = url.split('/gp/product/')[1].split('/')[0]
        return f"{base}/gp/product/{product_id}"
    return re.sub(r'/ref=.*$', '', url)

def clean_flipkart_url(url: str) -> str:
    """Clean Flipkart product URL by removing tracking parameters"""
    return re.sub(r'\?.*$', '', url)

def is_title_match(title: str, query: str) -> bool:
    """Check if product title matches search query"""
    title_words = set(re.findall(r'\w+', title.lower()))
    query_words = set(re.findall(r'\w+', query.lower()))
    
    # Calculate word overlap
    overlap = len(title_words.intersection(query_words))
    return overlap >= len(query_words) * 0.7  # At least 70% of query words should match

def is_exact_match(title: str, query: str) -> bool:
    """Check if title exactly matches query"""
    title_clean = ' '.join(re.findall(r'\w+', title.lower()))
    query_clean = ' '.join(re.findall(r'\w+', query.lower()))
    return query_clean in title_clean

def test_product_search():
    """Test product search functionality"""
    # Test cases
    test_cases = [
        ("Samsung Galaxy M34 5G", "amazon"),
        ("boAt Airdopes 141 Bluetooth TWS", "amazon"),
        ("OnePlus Nord Buds 2", "flipkart"),
        ("Lenovo IdeaPad Slim 3", "amazon")
    ]
    
    print("\nTesting product link fetching...")
    print("=================================")
    
    for product_name, vendor in test_cases:
        print(f"\nSearching for: {product_name} on {vendor}")
        try:
            if vendor == 'amazon':
                result = search_amazon_product(product_name)
            else:
                result = search_flipkart_product(product_name)
            
            if result:
                print("✓ Product found!")
                print(json.dumps(result, indent=2))
                
                # Verify the URL
                response = requests.head(result['url'], timeout=10, allow_redirects=True)
                print(f"URL Status: {response.status_code}")
                if response.status_code == 200:
                    print("✓ Link is valid and accessible")
                else:
                    print("⚠ Link returned non-200 status code")
            else:
                print("⚠ No results found")
                
        except Exception as e:
            print(f"⚠ Error: {str(e)}")

if __name__ == "__main__":
    test_product_search()