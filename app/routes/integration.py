from .. import models

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from typing import List, Dict, Any
import json
from sqlalchemy.orm import Session
from ..data_integration import email_parser, notification_monitor, offer_tracker
from ..services.email_service import email_service
from ..database import get_db

router = APIRouter(prefix="/integration", tags=["Data Integration"])

# New endpoint: fetch orders and update product catalog
@router.post("/fetch-orders-and-update-products")
def fetch_orders_and_update_products(
    email_address: str,
    password: str,
    provider: str = 'gmail',
    limit: int = 10,
    db: Session = Depends(get_db)
):
    """
    Fetch orders from email and update product catalog, handling deleted products properly.
    """
    try:
        mail = email_service.connect_email(email_address, password, provider)
        receipts = email_service.fetch_receipt_emails(mail, limit=limit, db_session=db)
        products_added = 0
        products_updated = 0
        products_reactivated = 0
        
        for receipt in receipts:
            if 'items' in receipt and receipt['items']:
                for item in receipt['items']:
                    item_name = item['name'].strip()
                    vendor = receipt.get('vendor', item.get('vendor', 'unknown'))
                    order_id = receipt.get('order_id', 'unknown')
                    
                    # Try to find existing product including deleted ones
                    prod = (
                        db.query(models.Product)
                        .filter(
                            models.Product.name.ilike(item_name),
                            models.Product.vendor == vendor,
                            models.Product.order_id == order_id
                        )
                        .first()
                    )
                    
                    # Extract item details
                    product_data = {
                        "name": item_name,
                        "description": item.get('description'),
                        "price": item.get('price'),
                        "product_link": item.get('product_link'),
                        "email_extract": receipt.get('email_extract'),
                        "vendor": vendor,
                        "order_id": order_id
                    }
                    
                    if not prod:
                        # Check if a deleted version exists
                        deleted_prod = (
                            db.query(models.Product)
                            .filter(
                                models.Product.name.ilike(item_name),
                                models.Product.vendor == vendor,
                                models.Product.order_id == order_id,
                                models.Product.is_deleted == 1
                            )
                            .first()
                        )
                        
                        if deleted_prod:
                            # Reactivate and update the deleted product
                            deleted_prod.is_deleted = 0
                            for key, value in product_data.items():
                                if value is not None:
                                    setattr(deleted_prod, key, value)
                            products_reactivated += 1
                        else:
                            # Create new product
                            new_prod = models.Product(**product_data)
                            db.add(new_prod)
                            products_added += 1
                    else:
                        # Update existing product with non-null values
                        for key, value in product_data.items():
                            if value is not None:
                                setattr(prod, key, value)
                        products_updated += 1
        
        if products_added > 0 or products_updated > 0 or products_reactivated > 0:
            db.commit()
            
        return {
            "orders_fetched": len(receipts),
            "products_added": products_added,
            "products_updated": products_updated,
            "products_reactivated": products_reactivated,
            "message": (
                f"Fetched {len(receipts)} orders. "
                f"{products_added} new products added, "
                f"{products_updated} products updated, and "
                f"{products_reactivated} deleted products reactivated in catalog."
            )
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching orders or updating products: {str(e)}")

@router.post("/parse-email")
def parse_email_receipt(email_content: Dict[str, Any]):
    """
    Patentable Endpoint: Parse transaction data from email receipts
    """
    try:
        content = email_content.get('content', '')
        result = email_parser.parse_email_receipt(content)
        
        if result:
            return {
                "success": True,
                "transaction": result,
                "message": "Transaction extracted successfully"
            }
        else:
            return {
                "success": False,
                "message": "No transaction data found in email"
            }
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error parsing email: {str(e)}")

@router.post("/parse-notification")
def parse_notification(notification_data: Dict[str, Any]):
    """
    Patentable Endpoint: Parse transaction data from notifications
    """
    try:
        text = notification_data.get('text', '')
        app_name = notification_data.get('app_name', '')
        
        result = notification_monitor.parse_notification(text, app_name)
        
        if result:
            return {
                "success": True,
                "transaction": result,
                "message": "Notification parsed successfully"
            }
        else:
            return {
                "success": False,
                "message": "No transaction data found in notification"
            }
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error parsing notification: {str(e)}")

@router.get("/offers")
def get_offers(vendor: str = None, category: str = None):
    """
    Patentable Endpoint: Get real-time offers and discounts
    """
    try:
        offers = offer_tracker.track_offers(vendor)
        
        if category:
            offers = [offer for offer in offers if offer.get('category') == category]
        
        return {
            "count": len(offers),
            "offers": offers,
            "timestamp": "2024-01-15T10:00:00Z"  # Would be actual timestamp
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching offers: {str(e)}")

@router.get("/offers/personalized")
def get_personalized_offers(category: str = None):
    """
    Patentable Endpoint: Get personalized offers based on user preferences
    """
    try:
        # For now, use test user ID - would be from authentication
        test_user_id = 1
        offers = offer_tracker.get_personalized_offers(test_user_id, category)
        
        return {
            "user_id": test_user_id,
            "count": len(offers),
            "offers": offers,
            "personalized": True
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching personalized offers: {str(e)}")

@router.post("/simulate-email")
def simulate_email_receipt(background_tasks: BackgroundTasks):
    """
    Test endpoint: Simulate receiving an email receipt
    """
    # Sample email content for testing
    sample_email = """
    From: order-update@amazon.in
    Subject: Your Amazon.in Order #123-4567890-1234567
    
    Hello Customer,
    
    Thank you for your order. Here are your order details:
    
    Items ordered:
    - Wireless Headphones: ₹2,499.00
    - Phone Case: ₹499.00
    
    Order Total: ₹2,998.00
    
    Order will be delivered by: Jan 20, 2024
    """
    
    background_tasks.add_task(
        email_parser.parse_email_receipt,
        sample_email
    )
    
    return {"message": "Email simulation started", "status": "processing"}

@router.post("/simulate-notification")
def simulate_notification(background_tasks: BackgroundTasks):
    """
    Test endpoint: Simulate receiving a transaction notification
    """
    sample_notification = "Your HDFC Bank account XX1234 is debited for ₹1,500.00 at AMAZON.IN"
    
    background_tasks.add_task(
        notification_monitor.parse_notification,
        sample_notification,
        "HDFC Bank"
    )
    
    return {"message": "Notification simulation started", "status": "processing"}