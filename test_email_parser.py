"""Test script for email parser product link fetching"""
from app.data_integration.enhanced_email_parser import email_parser
import json

# Sample email content for testing
SAMPLE_EMAIL = '''
Order Confirmation - Your Amazon.in order #123-4567890-1234567

Hello,

Thank you for your order. Here are your order details:

Order #123-4567890-1234567
Placed on October 25, 2025

Items in your order:
1. Samsung Galaxy M34 5G (Prism Silver,8GB,128GB) - ₹14,999
2. boAt Airdopes 141 Bluetooth TWS Earbuds - ₹1,299
3. Lenovo IdeaPad Slim 3 Intel Core i3 12th Gen - ₹35,990

Order Total: ₹52,288

Track your order: https://www.amazon.in/gp/your-account/order-details/123-4567890-1234567
'''

SAMPLE_HTML_EMAIL = '''
<html>
<body>
    <div class="order-details">
        <h2>Order Confirmation - Your Amazon.in order #123-4567890-1234567</h2>
        
        <div class="item-container">
            <div class="item-title">
                <a href="https://www.amazon.in/dp/B0C9JRHYYC">Samsung Galaxy M34 5G (Prism Silver,8GB,128GB)</a>
            </div>
            <div class="item-price">₹14,999</div>
        </div>
        
        <div class="item-container">
            <div class="item-title">
                <a href="https://www.amazon.in/dp/B09M3Z5FNX">boAt Airdopes 141 Bluetooth TWS Earbuds</a>
            </div>
            <div class="item-price">₹1,299</div>
        </div>
        
        <div class="item-container">
            <div class="item-title">
                <a href="https://www.amazon.in/dp/B0CCXFYJX4">Lenovo IdeaPad Slim 3 Intel Core i3 12th Gen</a>
            </div>
            <div class="item-price">₹35,990</div>
        </div>
    </div>
</body>
</html>
'''

def test_text_email_parsing():
    """Test parsing of plain text email"""
    print("\nTesting plain text email parsing...")
    
    vendor = email_parser._identify_vendor(SAMPLE_EMAIL)
    assert vendor == 'amazon', f"Expected vendor 'amazon', got {vendor}"
    print(f"✓ Vendor detection: {vendor}")
    
    items = email_parser._extract_product_details_from_email(SAMPLE_EMAIL, vendor)
    print("\nExtracted items from text email:")
    for item in items:
        print(f"\nProduct: {item['name']}")
        print(f"Price: ₹{item['price']}")
        print(f"Link: {item.get('product_link', 'No link found')}")
        print(f"Link confidence: {item.get('link_confidence', 'N/A')}")
        print(f"Link source: {item.get('link_source', 'N/A')}")
        if 'match_score' in item:
            print(f"Match score: {item['match_score']}")

def test_html_email_parsing():
    """Test parsing of HTML email"""
    print("\nTesting HTML email parsing...")
    
    vendor = email_parser._identify_vendor(SAMPLE_HTML_EMAIL)
    assert vendor == 'amazon', f"Expected vendor 'amazon', got {vendor}"
    print(f"✓ Vendor detection: {vendor}")
    
    items = email_parser._extract_product_details_from_email(SAMPLE_HTML_EMAIL, vendor)
    print("\nExtracted items from HTML email:")
    for item in items:
        print(f"\nProduct: {item['name']}")
        print(f"Price: ₹{item['price']}")
        print(f"Link: {item.get('product_link', 'No link found')}")
        print(f"Link confidence: {item.get('link_confidence', 'N/A')}")
        print(f"Link source: {item.get('link_source', 'N/A')}")
        if 'match_score' in item:
            print(f"Match score: {item['match_score']}")

def test_with_real_product():
    """Test with a known real product"""
    print("\nTesting with real product lookup...")
    
    # Test with a real product name that should exist
    test_products = [
        ("Samsung Galaxy M34 5G", "amazon"),
        ("boAt Airdopes 141", "amazon"),
        ("OnePlus Nord Buds 2", "flipkart")
    ]
    
    for product_name, vendor in test_products:
        print(f"\nTesting: {product_name} on {vendor}")
        items = email_parser._extract_product_details_from_email(
            f"Order for {product_name} - ₹999", 
            vendor
        )
        
        if items:
            item = items[0]
            print(f"Product: {item['name']}")
            print(f"Link: {item.get('product_link', 'No link found')}")
            print(f"Link confidence: {item.get('link_confidence', 'N/A')}")
            print(f"Link source: {item.get('link_source', 'N/A')}")
            
            # Verify the link
            if 'product_link' in item:
                import requests
                try:
                    response = requests.head(item['product_link'], allow_redirects=True, timeout=10)
                    print(f"Link status: {response.status_code}")
                    print(f"Final URL: {response.url}")
                    if response.status_code == 200:
                        print("✓ Link is valid and accessible")
                    else:
                        print("⚠ Link returned non-200 status code")
                except Exception as e:
                    print(f"⚠ Error checking link: {e}")
        else:
            print("No items extracted!")

if __name__ == "__main__":
    print("Testing email parser product link fetching...")
    
    try:
        test_text_email_parsing()
        test_html_email_parsing()
        test_with_real_product()
        print("\n✓ All tests completed")
    except Exception as e:
        print(f"\n⚠ Test failed: {e}")