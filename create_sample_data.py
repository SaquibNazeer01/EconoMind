# create_sample_data.py
import sys
import os
from datetime import datetime, timedelta
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.database import SessionLocal
from app import models
from app.utils.security import get_password_hash

def create_sample_data():
    db = SessionLocal()
    
    try:
        # Create a test user if not exists
        user = db.query(models.User).filter(models.User.email == "test@example.com").first()
        if not user:
            user = models.User(
                email="test@example.com",
                hashed_password=get_password_hash("testpassword123"),
                full_name="Test User"
            )
            db.add(user)
            db.commit()
            db.refresh(user)
        
        # Create sample transactions
        sample_transactions = [
            {"amount": 25.50, "description": "Lunch at restaurant", "category": "Food", "date": datetime.utcnow() - timedelta(days=1)},
            {"amount": 45.00, "description": "Groceries", "category": "Food", "date": datetime.utcnow() - timedelta(days=2)},
            {"amount": 15.99, "description": "Netflix subscription", "category": "Entertainment", "date": datetime.utcnow() - timedelta(days=5)},
            {"amount": 32.75, "description": "Uber ride", "category": "Transport", "date": datetime.utcnow() - timedelta(days=3)},
            {"amount": 89.99, "description": "Amazon purchase", "category": "Shopping", "date": datetime.utcnow() - timedelta(days=7)}
        ]
        
        for transaction_data in sample_transactions:
            transaction = models.Transaction(
                **transaction_data,
                user_id=user.id
            )
            db.add(transaction)
        
        db.commit()
        print("✅ Sample data created successfully!")
        
    except Exception as e:
        db.rollback()
        print(f"❌ Error creating sample data: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    create_sample_data()