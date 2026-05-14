# app/routes/transactions.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Dict, Any
from ..database import get_db
from .. import models, schemas
from ..ai_services import nlp_processor, category_predictor, xai_explainer
from datetime import datetime

router = APIRouter(prefix="/transactions", tags=["Transactions"])

@router.post("/", response_model=schemas.TransactionOut)
def create_transaction(
    transaction: schemas.TransactionCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new transaction with AI-powered categorization and XAI explanations.
    Patentable Feature: Automated expense categorization with explainable AI insights.
    """
    # For now, we'll use a test user ID. Later we'll get this from authentication.
    test_user_id = 1
    
    # Use AI to enhance transaction data
    enhanced_data = _enhance_with_ai({
        "description": transaction.description,
        "amount": transaction.amount,
        "category": transaction.category
    })
    
    db_transaction = models.Transaction(
        amount=transaction.amount,
        description=transaction.description,
        category=enhanced_data["final_category"],
        date=transaction.date or datetime.utcnow(),
        user_id=test_user_id
    )
    
    db.add(db_transaction)
    db.commit()
    db.refresh(db_transaction)
    
    # Store AI analysis separately (could be in a different table in production)
    # For now, we'll return it in the response
    response_data = {
        **db_transaction.__dict__,
        "ai_analysis": enhanced_data["ai_analysis"],
        "xai_explanations": enhanced_data["xai_explanations"],
        "recommendations": enhanced_data["recommendations"]
    }
    
    # Remove SQLAlchemy internal attributes
    response_data.pop('_sa_instance_state', None)
    
    return response_data

@router.get("/", response_model=List[schemas.TransactionOut])
def get_all_transactions(db: Session = Depends(get_db)):
    """
    Get all transactions for the current user.
    """
    # For now, get transactions for test user
    test_user_id = 1
    transactions = db.query(models.Transaction).filter(
        models.Transaction.user_id == test_user_id
    ).order_by(models.Transaction.date.desc()).all()
    return transactions

@router.get("/{transaction_id}", response_model=schemas.TransactionOut)
def get_transaction(transaction_id: int, db: Session = Depends(get_db)):
    """
    Get a specific transaction by ID.
    """
    test_user_id = 1
    transaction = db.query(models.Transaction).filter(
        models.Transaction.id == transaction_id,
        models.Transaction.user_id == test_user_id
    ).first()
    
    if not transaction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found"
        )
    
    return transaction

@router.get("/{transaction_id}/analysis")
def get_transaction_analysis(transaction_id: int, db: Session = Depends(get_db)):
    """
    Patentable Endpoint: Get comprehensive AI analysis for a transaction.
    Returns NLP processing, category prediction, and XAI explanations.
    """
    test_user_id = 1
    transaction = db.query(models.Transaction).filter(
        models.Transaction.id == transaction_id,
        models.Transaction.user_id == test_user_id
    ).first()
    
    if not transaction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found"
        )
    
    # Generate fresh AI analysis
    analysis = _enhance_with_ai({
        "description": transaction.description,
        "amount": transaction.amount,
        "category": transaction.category
    })
    
    return {
        "transaction_id": transaction.id,
        "description": transaction.description,
        "amount": transaction.amount,
        "final_category": transaction.category,
        "ai_analysis": analysis["ai_analysis"],
        "xai_explanations": analysis["xai_explanations"],
        "recommendations": analysis["recommendations"],
        "timestamp": datetime.utcnow().isoformat()
    }

@router.delete("/{transaction_id}")
def delete_transaction(transaction_id: int, db: Session = Depends(get_db)):
    """
    Delete a specific transaction.
    """
    test_user_id = 1
    transaction = db.query(models.Transaction).filter(
        models.Transaction.id == transaction_id,
        models.Transaction.user_id == test_user_id
    ).first()
    
    if not transaction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found"
        )
    
    db.delete(transaction)
    db.commit()
    
    return {"message": "Transaction deleted successfully"}

@router.get("/summary/categories")
def get_category_summary(db: Session = Depends(get_db)):
    """
    Get spending summary by category with AI-enhanced insights.
    """
    test_user_id = 1
    
    # Get all transactions for the user
    transactions = db.query(models.Transaction).filter(
        models.Transaction.user_id == test_user_id
    ).all()
    
    # Calculate category totals
    category_totals = {}
    for transaction in transactions:
        category = transaction.category or "Uncategorized"
        if category not in category_totals:
            category_totals[category] = 0
        category_totals[category] += transaction.amount
    
    # Generate AI insights for spending patterns
    insights = _generate_spending_insights(transactions, category_totals)
    
    return {
        "category_totals": category_totals,
        "total_spent": sum(category_totals.values()),
        "insights": insights,
        "transaction_count": len(transactions)
    }

@router.get("/analysis/spending-patterns")
def analyze_spending_patterns(db: Session = Depends(get_db)):
    """
    Patentable Endpoint: Advanced spending pattern analysis with AI insights.
    """
    test_user_id = 1
    transactions = db.query(models.Transaction).filter(
        models.Transaction.user_id == test_user_id
    ).all()
    
    if not transactions:
        return {"message": "No transactions found for analysis"}
    
    # Analyze spending patterns
    patterns = _analyze_spending_patterns(transactions)
    
    return {
        "analysis_date": datetime.utcnow().isoformat(),
        "total_transactions": len(transactions),
        "spending_patterns": patterns,
        "recommendations": _generate_pattern_recommendations(patterns)
    }

@router.post("/bulk-analyze")
def bulk_analyze_transactions(descriptions: List[str], db: Session = Depends(get_db)):
    """
    Patentable Endpoint: Bulk analysis of transaction descriptions for categorization.
    Useful for processing multiple transactions at once.
    """
    results = []
    
    for description in descriptions:
        analysis = _enhance_with_ai({"description": description, "amount": 0})
        results.append({
            "description": description,
            "predicted_category": analysis["final_category"],
            "confidence": analysis["ai_analysis"]["confidence"],
            "key_insights": analysis["recommendations"]
        })
    
    return {
        "analysis_type": "bulk_categorization",
        "processed_count": len(descriptions),
        "results": results
    }

def _enhance_with_ai(transaction_data: dict) -> dict:
    """
    Patentable Method: Enhanced transaction processing with AI and XAI.
    This is the core innovation - combining NLP, ML, and XAI for financial insights.
    """
    # NLP processing for entity extraction
    nlp_analysis = nlp_processor.extract_transaction_details(
        transaction_data.get('description', '')
    )
    
    # AI category prediction with confidence scores
    prediction = category_predictor.predict_category(
        transaction_data.get('description', ''),
        transaction_data.get('amount')
    )
    
    # XAI explanations for transparency
    xai_explanations = xai_explainer.generate_explanation(
        {
            **transaction_data,
            **nlp_analysis
        },
        prediction["predicted_category"],
        prediction["confidence"]
    )
    
    # Determine final category (prioritize manual input, then AI prediction)
    final_category = (
        transaction_data.get('category') or 
        prediction["predicted_category"] or 
        nlp_analysis.get("preliminary_category") or 
        "Other"
    )
    
    return {
        "final_category": final_category,
        "ai_analysis": {
            "nlp_analysis": nlp_analysis,
            "prediction": prediction,
            "confidence": float(prediction["confidence"])
        },
        "xai_explanations": xai_explanations,
        "recommendations": xai_explanations.get("actionable_insights", [])
    }

def _generate_spending_insights(transactions: List[models.Transaction], category_totals: Dict[str, float]) -> List[Dict[str, Any]]:
    """Generate AI-powered spending insights"""
    insights = []
    
    # Check for high spending categories
    for category, total in category_totals.items():
        if total > 1000:  # Example threshold
            insights.append({
                "type": "high_spending_alert",
                "category": category,
                "amount": total,
                "message": f"High spending in {category} category: ₹{total:.2f}",
                "suggestion": "Consider setting a budget for this category"
            })
    
    # Check for frequent transactions
    recent_transactions = [t for t in transactions if t.date and (datetime.utcnow() - t.date).days < 7]
    if len(recent_transactions) > 10:
        insights.append({
            "type": "frequent_transactions",
            "count": len(recent_transactions),
            "message": "High number of transactions this week",
            "suggestion": "Review your spending frequency"
        })
    
    return insights

def _analyze_spending_patterns(transactions: List[models.Transaction]) -> Dict[str, Any]:
    """Analyze spending patterns across different dimensions"""
    # Group by category
    by_category = {}
    for transaction in transactions:
        category = transaction.category or "Uncategorized"
        if category not in by_category:
            by_category[category] = []
        by_category[category].append(transaction)
    
    # Analyze temporal patterns
    weekday_spending = {i: 0 for i in range(7)}  # 0=Monday, 6=Sunday
    for transaction in transactions:
        if transaction.date:
            weekday_spending[transaction.date.weekday()] += transaction.amount
    
    # Amount distribution
    amounts = [t.amount for t in transactions if t.amount]
    avg_amount = sum(amounts) / len(amounts) if amounts else 0
    
    return {
        "by_category": {
            category: {
                "count": len(transactions),
                "total_amount": sum(t.amount for t in transactions),
                "average_amount": sum(t.amount for t in transactions) / len(transactions) if transactions else 0
            }
            for category, transactions in by_category.items()
        },
        "temporal_patterns": {
            "weekday_distribution": weekday_spending,
            "most_active_day": max(weekday_spending.items(), key=lambda x: x[1])[0] if weekday_spending else None
        },
        "amount_analysis": {
            "average_transaction": avg_amount,
            "largest_transaction": max(amounts) if amounts else 0,
            "smallest_transaction": min(amounts) if amounts else 0
        }
    }

def _generate_pattern_recommendations(patterns: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Generate recommendations based on spending patterns"""
    recommendations = []
    
    # Category-based recommendations
    for category, data in patterns["by_category"].items():
        if data["total_amount"] > 2000:  # Example threshold
            recommendations.append({
                "type": "budget_suggestion",
                "category": category,
                "current_spending": data["total_amount"],
                "suggestion": f"Consider setting a monthly budget of ₹{data['total_amount'] * 0.8:.2f} for {category}",
                "potential_savings": data["total_amount"] * 0.2
            })
    
    # Temporal recommendations
    most_active_day = patterns["temporal_patterns"]["most_active_day"]
    if most_active_day is not None:
        day_name = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"][most_active_day]
        recommendations.append({
            "type": "temporal_pattern",
            "pattern": f"Highest spending on {day_name}s",
            "suggestion": "Plan activities on other days to balance spending"
        })
    
    return recommendations