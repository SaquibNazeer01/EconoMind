# c:\EconoMind\test_custom_platform.py

import sys
sys.path.append(r'c:\EconoMind')


from app.services.ecommerce_service import ecommerce_service

def test_custom_platform():
    """Tests the custom e-commerce platform integration."""

    print("Testing custom platform integration with Amazon...")
    print("Please ensure you have set the AMAZON_EMAIL and AMAZON_PASSWORD environment variables.")

    # Search for a product on the custom platform
    result = ecommerce_service.search_product("Test Product", "amazon_custom")

    # Print the result
    print("Result from custom platform:")
    print(result)

    # Assert that the result is not None
    assert result is not None

if __name__ == "__main__":
    test_custom_platform()
