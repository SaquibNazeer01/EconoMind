"""Test email parser with product search service"""
import pytest
import email
from email.mime.text import MIMEText
from app.data_integration.email_parser import EmailParser
from app.services.product_search import product_search

def create_test_email(subject, from_addr, body_text):
    """Create a test email message"""
    msg = MIMEText(body_text)
    msg['Subject'] = subject
    msg['From'] = from_addr
    return msg.as_string()

def test_amazon_email_parsing():
    """Test parsing Amazon order emails"""
    # Sample Amazon order confirmation email
    amazon_email = create_test_email(
        subject="Your Amazon.in order #123-456789",
        from_addr="auto-confirm@amazon.in",
        body_text="""
Your order has been placed!

Order Details:
Samsung Galaxy M34 5G (16GB, 128GB)
Price: ₹18,999.00
"""
    )
    
    parser = EmailParser()
    result = parser.parse_email_receipt(amazon_email)
    
    assert result is not None
    assert result["vendor"] == "amazon"
    assert result["amount"] == 18999.00
    assert result["order_id"] == "123-456789"
    assert len(result["items"]) == 1
    
    # Print analysis details
    print("\n===== Amazon Email Analysis =====")
    print(f"Subject: {result['subject']}")
    print(f"Order ID: {result['order_id']}")
    print(f"Amount: ₹{result['amount']}")
    print(f"\nItems found:")
    
    for item in result["items"]:
        print(f"\nItem: {item['name']}")
        print(f"Price: ₹{item['price']}")
        if item.get('product_link'):
            print(f"Direct link: {item['product_link']}")
        else:
            search_link = product_search.generate_search_link(item["name"], result["vendor"])
            assert search_link is not None, f"Failed to generate search link for {item['name']}"
            print(f"Search link: {search_link}")

def test_flipkart_email_parsing():
    """Test parsing Flipkart order emails"""
    # Sample Flipkart order confirmation email
    flipkart_email = create_test_email(
        subject="Your Flipkart order has been placed",
        from_addr="orders@flipkart.com",
        body_text="""
Thank you for shopping with us!

Order ID: OD123456789
OnePlus Nord CE 3 Lite 5G (8GB, 128GB)
Price: ₹19,999.00
"""
    )
    
    parser = EmailParser()
    result = parser.parse_email_receipt(flipkart_email)
    
    assert result is not None
    assert result["vendor"] == "flipkart"
    assert result["amount"] == 19999.00
    assert result["order_id"] == "OD123456789"
    assert len(result["items"]) == 1
    
    # Print analysis details
    print("\n===== Flipkart Email Analysis =====")
    print(f"Subject: {result['subject']}")
    print(f"Order ID: {result['order_id']}")
    print(f"Amount: ₹{result['amount']}")
    print(f"\nItems found:")
    
    for item in result["items"]:
        print(f"\nItem: {item['name']}")
        print(f"Price: ₹{item['price']}")
        if item.get('product_link'):
            print(f"Direct link: {item['product_link']}")
        else:
            search_link = product_search.generate_search_link(item["name"], result["vendor"])
            assert search_link is not None, f"Failed to generate search link for {item['name']}"
            print(f"Search link: {search_link}")

if __name__ == "__main__":
    pytest.main([__file__])