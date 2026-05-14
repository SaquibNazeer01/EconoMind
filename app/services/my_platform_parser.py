
# c:\EconoMind\app\services\my_platform_parser.py

import os
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

def amazon_fetch_orders(product_name, config):
    """
    This function logs in to Amazon.in and fetches the raw order data.
    """
    print(f"Fetching orders for '{product_name}' from {config['vendor_name']}")

    email = os.environ.get('AMAZON_EMAIL')
    password = os.environ.get('AMAZON_PASSWORD')

    if not email or not password:
        raise ValueError("Please set the AMAZON_EMAIL and AMAZON_PASSWORD environment variables.")

    options = webdriver.ChromeOptions()
    options.add_argument("--headless")  # Run in headless mode
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)

    try:
        # Navigate to the login page
        driver.get(config["login_url"])

        # Enter email
        email_field = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "ap_email"))
        )
        email_field.send_keys(email)
        driver.find_element(By.ID, "continue").click()

        # Enter password
        password_field = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "ap_password"))
        )
        password_field.send_keys(password)
        driver.find_element(By.ID, "signInSubmit").click()

        # Wait for the login to complete
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "nav-main"))
        )

        # Navigate to the order history page
        driver.get(config["order_history_url"])

        # Get the page source
        return driver.page_source

    finally:
        driver.quit()

def amazon_parse_orders(raw_data, config):
    """
    This function parses the raw order data from Amazon.
    """
    from bs4 import BeautifulSoup

    print(f"Parsing orders for {config['vendor_name']}")

    soup = BeautifulSoup(raw_data, 'html.parser')

    # Find the first order container
    order = soup.find("div", class_=config["selectors"]["order_container"])

    if order:
        order_id = order.find("bdi").text.strip()
        order_date = order.find("span", class_="order-date-invoice-item").text.strip()
        order_total = order.find("span", class_="a-color-secondary").find("span").text.strip()

        # Find the first item in the order
        item = order.find("div", class_=config["selectors"]["item_container"])
        if item:
            item_name = item.find("a").text.strip()
            item_price = order.find("span", class_="a-color-secondary").find("span").text.strip()

            return {
                "title": item_name,
                "url": "https://www.amazon.in" + item.find("a")["href"],
                "confidence": "high",
                "price": item_price,
                "order_id": order_id,
                "order_date": order_date,
                "order_total": order_total,
            }

    return None
