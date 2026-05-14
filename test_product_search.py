"""Simple test for product link fetching"""
import sys
import os

# Add the project root to Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from app.services.ecommerce_service import ecommerce_service

def test_product_search():
    """Test direct product search through ecommerce service"""
    
    # Test cases with real products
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
            result = ecommerce_service.search_product(product_name, vendor)
            
            if result:
                print("✓ Product found!")
                print(f"Title: {result.get('title', 'N/A')}")
                print(f"URL: {result.get('url', 'N/A')}")
                print(f"Confidence: {result.get('confidence', 'N/A')}")
                print(f"Match type: {result.get('match_type', 'N/A')}")
                
                # Verify the URL
                import requests
                try:
                    response = requests.head(result['url'], timeout=10, allow_redirects=True)
                    print(f"URL Status: {response.status_code}")
                    if response.status_code == 200:
                        print("✓ Link is valid and accessible")
                    else:
                        print("⚠ Link returned non-200 status code")
                except Exception as e:
                    print(f"⚠ Error checking URL: {str(e)}")
            else:
                print("⚠ No results found")
                
        except Exception as e:
            print(f"⚠ Error: {str(e)}")

if __name__ == "__main__":
    test_product_search()