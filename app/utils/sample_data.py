# app/utils/sample_data.py
from sqlalchemy.orm import Session
from .. import models
from ..utils.security import get_password_hash
from datetime import datetime, timedelta
import random

def create_sample_user_and_data(db: Session):
    """Create sample user and transaction data for demonstration"""
    
    # Create sample user if not exists
    user = db.query(models.User).filter(models.User.email == "user@example.com").first()
    if not user:
        user = models.User(
            email="user@example.com",
            hashed_password=get_password_hash("password123"),
            full_name="Demo User"
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    
    # Clear existing transactions for this user
    db.query(models.Transaction).filter(models.Transaction.user_id == user.id).delete()
    db.commit()
    
    # Create sample transactions
    categories = ["Food", "Shopping", "Transport", "Entertainment", "Utilities", "Healthcare"]
    descriptions = {
        "Food": ["Lunch at restaurant", "Groceries", "Coffee shop", "Food delivery", "Dinner out"],
        "Shopping": ["Amazon purchase", "Clothing store", "Electronics", "Online shopping", "Bookstore"],
        "Transport": ["Uber ride", "Fuel payment", "Public transport", "Taxi", "Car maintenance"],
        "Entertainment": ["Movie tickets", "Netflix subscription", "Concert", "Game purchase", "Streaming service"],
        "Utilities": ["Electricity bill", "Internet bill", "Mobile recharge", "Water bill", "Gas bill"],
        "Healthcare": ["Pharmacy", "Doctor visit", "Medicines", "Health checkup", "Insurance payment"]
    }
    
    transactions = []
    for i in range(50):  # Create 50 sample transactions
        category = random.choice(categories)
        description = random.choice(descriptions[category])
        
        transaction = models.Transaction(
            amount=round(random.uniform(50, 2000), 2),
            description=description,
            category=category,
            date=datetime.now() - timedelta(days=random.randint(0, 60)),
            user_id=user.id
        )
        transactions.append(transaction)
    
    db.add_all(transactions)
    db.commit()

    _ensure_sample_products(db)
    _ensure_sample_iot_devices(db, user.id)
    
    return {"user_id": user.id, "transactions_created": len(transactions)}

def get_sample_user_id(db: Session):
    """Get the sample user ID for demonstration"""
    user = db.query(models.User).filter(models.User.email == "user@example.com").first()
    return user.id if user else None


def _ensure_sample_products(db: Session) -> None:
    existing = db.query(models.Product).count()
    if existing:
        return

    sample_catalog = [
        {
            "name": "Dyson V12 Detect",
            "vendor": "dyson",
            "platform": "Amazon",
            "order_id": "DY-1001",
            "price": 45999.0,
            "purchase_days_ago": 120,
            "warranty_days": 365,
            "return_days": 30,
            "replacement_contact": "Dyson Concierge",
            "invoice_url": "https://example.com/invoices/dyson.pdf"
        },
        {
            "name": "Samsung BESPOKE Refrigerator",
            "vendor": "samsung",
            "platform": "Flipkart",
            "order_id": "SM-2042",
            "price": 67990.0,
            "purchase_days_ago": 320,
            "warranty_days": 730,
            "return_days": 10,
            "replacement_contact": "Samsung Service",
            "invoice_url": "https://example.com/invoices/samsung.pdf"
        },
        {
            "name": "Apple Watch Ultra",
            "vendor": "apple",
            "platform": "Apple",
            "order_id": "AP-5512",
            "price": 89999.0,
            "purchase_days_ago": 25,
            "warranty_days": 365,
            "return_days": 14,
            "replacement_contact": "Apple Care",
            "invoice_url": "https://example.com/invoices/apple.pdf"
        },
    ]

    for item in sample_catalog:
        purchase_date = datetime.utcnow() - timedelta(days=item["purchase_days_ago"])
        product = models.Product(
            name=item["name"],
            description=f"Sample catalog entry for {item['name']}",
            vendor=item["vendor"],
            platform=item["platform"],
            order_id=item["order_id"],
            price=item["price"],
            email_extract=None,
            product_link="https://example.com/product"
        )
        db.add(product)
        db.commit()
        db.refresh(product)

        lifecycle = models.ProductLifecycle(
            product_id=product.id,
            purchase_date=purchase_date,
            warranty_expires_at=purchase_date + timedelta(days=item["warranty_days"]),
            return_window_end=purchase_date + timedelta(days=item["return_days"]),
            replacement_contact=item["replacement_contact"]
        )
        db.add(lifecycle)

        invoice = models.ProductInvoice(
            product_id=product.id,
            invoice_number=item["order_id"],
            invoice_url=item["invoice_url"],
            invoice_total=item["price"],
            invoice_date=purchase_date,
            source="sample"
        )
        db.add(invoice)

    db.commit()


def _ensure_sample_iot_devices(db: Session, user_id: int) -> None:
    existing = db.query(models.IoTDevice).count()
    if existing:
        return

    devices = [
        {
            "name": "Pantry Temperature",
            "device_type": "temperature",
            "location": "Kitchen",
            "threshold_min": 15.0,
            "threshold_max": 28.0,
            "user_id": user_id,
            "last_reading_value": 26.5,
            "last_reading_unit": "°C",
        },
        {
            "name": "Freezer Health",
            "device_type": "vibration",
            "location": "Utility",
            "threshold_min": 0.0,
            "threshold_max": 4.0,
            "user_id": user_id,
            "last_reading_value": 2.0,
            "last_reading_unit": "°C",
        },
        {
            "name": "Water Leak Sensor",
            "device_type": "leak",
            "location": "Basement",
            "threshold_min": 0.0,
            "threshold_max": 0.5,
            "user_id": user_id,
            "last_reading_value": 0.0,
            "last_reading_unit": "mm",
        },
    ]

    alerts_to_seed = []
    for data in devices:
        device = models.IoTDevice(**data)
        db.add(device)
        db.commit()
        db.refresh(device)
        if device.name == "Water Leak Sensor":
            alerts_to_seed.append(
                models.IoTAlert(
                    device_id=device.id,
                    title="Leak detected",
                    message="Moisture levels exceeded safe range.",
                    severity="danger",
                    status="open",
                    created_at=datetime.utcnow() - timedelta(hours=3)
                )
            )

    if alerts_to_seed:
        db.add_all(alerts_to_seed)
        db.commit()