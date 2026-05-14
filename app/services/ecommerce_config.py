
# c:\EconoMind\app\services\ecommerce_config.py

from .my_platform_parser import amazon_fetch_orders, amazon_parse_orders

CUSTOM_ECOMMERCE_CONFIG = {
    "amazon_custom": {
        "vendor_name": "Amazon (Custom)",
        "login_url": "https://www.amazon.in/ap/signin?openid.pape.max_auth_age=0&openid.return_to=https%3A%2F%2Fwww.amazon.in%2F%3Fref_%3Dnav_ya_signin&openid.identity=http%3A%2F%2Fspecs.openid.net%2Fauth%2F2.0%2Fidentifier_select&openid.assoc_handle=inflex&openid.mode=checkid_setup&openid.claimed_id=http%3A%2F%2Fspecs.openid.net%2Fauth%2F2.0%2Fidentifier_select&openid.ns=http%3A%2F%2Fspecs.openid.net%2Fauth%2F2.0&",
        "order_history_url": "https://www.amazon.in/gp/your-account/order-history",
        "selectors": {
            "order_container": "div.order-card",
            "item_container": "div.a-fixed-left-grid-inner",
        },
        "fetch_orders_func": amazon_fetch_orders,
        "parse_orders_func": amazon_parse_orders,
    }
}
