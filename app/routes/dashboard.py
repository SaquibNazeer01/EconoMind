# app/routes/dashboard.py
from pydantic import BaseModel
from ..utils.sample_data import create_sample_user_and_data, get_sample_user_id
from fastapi import APIRouter, Depends, HTTPException
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../services')))
from app.services.my_platform_scraper import fetch_amazon_orders

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

@router.get("/amazon-orders")
def get_amazon_orders():
    """
    Endpoint to fetch last 5 Amazon orders using Selenium scraper
    """
    try:
        orders = fetch_amazon_orders()
        return {"orders": orders}
    except Exception as e:
        return {"error": str(e)}
from sqlalchemy.orm import Session
from typing import Dict, List, Any, Optional
from ..database import get_db
from .. import models
from ..ai_services import category_predictor, xai_explainer
from datetime import datetime, timedelta
import statistics
from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Dict, List, Any
from ..database import get_db
from .. import models, schemas  # Make sure schemas is imported
from ..ai_services import category_predictor, xai_explainer
from datetime import datetime, timedelta
import statistics
from collections import defaultdict
from ..utils.sample_data import create_sample_user_and_data, get_sample_user_id

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

class TransactionCreate(BaseModel):
    amount: float
    description: str
    category: Optional[str] = None
    date: Optional[datetime] = None
    
@router.get("/overview")
def get_dashboard_overview(db: Session = Depends(get_db)):
    """
    Patentable Endpoint: Comprehensive dashboard overview with AI insights
    """
    # Get or create sample user
    user_id = get_sample_user_id(db)
    if not user_id:
        result = create_sample_user_and_data(db)
        user_id = result["user_id"]
    
    # Get user transactions
    transactions = db.query(models.Transaction).filter(
        models.Transaction.user_id == user_id
    ).all()
    
    if not transactions:
        return {"message": "No transactions found", "setup_required": True}
    
    # Calculate key metrics
    total_spent = sum(t.amount for t in transactions)
    avg_transaction = total_spent / len(transactions) if transactions else 0
    transaction_count = len(transactions)
    
    # Category analysis
    category_stats = _analyze_categories(transactions)
    
    # Spending trends
    spending_trends = _analyze_spending_trends(transactions)
    
    # AI-powered insights
    ai_insights = _generate_ai_insights(transactions, category_stats)
    
    return {
        "user_id": user_id,
        "summary": {
            "total_spent": total_spent,
            "avg_transaction": avg_transaction,
            "transaction_count": transaction_count,
            "time_period": _get_time_period(transactions)
        },
        "category_analysis": category_stats,
        "spending_trends": spending_trends,
        "ai_insights": ai_insights,
        "last_updated": datetime.now().isoformat()
    }

@router.get("/spending-analysis")
def get_spending_analysis(db: Session = Depends(get_db)):
    """
    Patentable Endpoint: Advanced spending analysis with XAI explanations
    """
    test_user_id = 1
    transactions = db.query(models.Transaction).filter(
        models.Transaction.user_id == test_user_id
    ).all()
    
    analysis = {
        "weekly_patterns": _analyze_weekly_patterns(transactions),
        "monthly_trends": _analyze_monthly_trends(transactions),
        "category_breakdown": _get_detailed_category_analysis(transactions),
        "anomaly_detection": _detect_anomalies(transactions),
        "savings_opportunities": _identify_savings_opportunities(transactions)
    }
    
    return analysis

@router.get("/predictions")
def get_ai_predictions(db: Session = Depends(get_db)):
    """
    Patentable Endpoint: AI-powered spending predictions and recommendations
    """
    test_user_id = 1
    transactions = db.query(models.Transaction).filter(
        models.Transaction.user_id == test_user_id
    ).all()
    
    if not transactions:
        return {"message": "Insufficient data for predictions"}
    
    return {
        "spending_forecast": _predict_spending_trends(transactions),
        "budget_recommendations": _generate_budget_recommendations(transactions),
        "category_predictions": _predict_category_trends(transactions),
        "optimal_timing": _suggest_optimal_timing(transactions)
    }


@router.get("/notifications", response_model=List[schemas.DashboardNotification])
def dashboard_notifications(limit: int = 25, db: Session = Depends(get_db)):
    now = datetime.utcnow()
    items: List[schemas.DashboardNotification] = []

    # Warranty & return reminders
    lifecycles = db.query(models.ProductLifecycle).join(models.Product).filter(models.Product.is_deleted == 0).all()
    for lifecycle in lifecycles:
        product_name = lifecycle.product.name if lifecycle.product else "Product"
        if lifecycle.warranty_expires_at:
            days_left = (lifecycle.warranty_expires_at - now).days
            if days_left <= 60:
                severity = "warning" if days_left >= 0 else "danger"
                items.append(
                    schemas.DashboardNotification(
                        id=f"warranty-{lifecycle.id}",
                        title=f"Warranty expiring: {product_name}",
                        body=f"Warranty ends on {lifecycle.warranty_expires_at.strftime('%d %b %Y')} ({days_left} days).",
                        category="warranty",
                        severity=severity,
                        action_label="View product",
                        action_payload={"product_id": lifecycle.product_id},
                        created_at=lifecycle.updated_at or lifecycle.created_at or now,
                    )
                )
        if lifecycle.return_window_end:
            days_left = (lifecycle.return_window_end - now).days
            if days_left <= 15:
                severity = "warning" if days_left >= 0 else "danger"
                items.append(
                    schemas.DashboardNotification(
                        id=f"return-{lifecycle.id}",
                        title=f"Return window closing: {product_name}",
                        body=f"Return/replacement valid until {lifecycle.return_window_end.strftime('%d %b %Y')}.",
                        category="return",
                        severity=severity,
                        action_label="Review policy",
                        action_payload={"product_id": lifecycle.product_id},
                        created_at=lifecycle.updated_at or lifecycle.created_at or now,
                    )
                )

    # Recent invoices
    invoices = db.query(models.ProductInvoice).order_by(models.ProductInvoice.created_at.desc()).limit(10).all()
    for invoice in invoices:
        product_name = invoice.product.name if invoice.product else "Product"
        items.append(
            schemas.DashboardNotification(
                id=f"invoice-{invoice.id}",
                title=f"Invoice saved: {product_name}",
                body=(
                    f"Invoice {invoice.invoice_number or '#'} dated "
                    f"{invoice.invoice_date.strftime('%d %b %Y') if invoice.invoice_date else 'recently'}"
                ),
                category="invoice",
                severity="info",
                action_label="Open invoice" if invoice.invoice_url else None,
                action_payload={"invoice_id": invoice.id, "url": invoice.invoice_url} if invoice.invoice_url else {"invoice_id": invoice.id},
                created_at=invoice.created_at or now,
            )
        )

    # IoT alerts (reuse open alerts for dashboard button)
    iot_alerts = db.query(models.IoTAlert).filter(models.IoTAlert.status == "open").order_by(models.IoTAlert.created_at.desc()).limit(10).all()
    for alert in iot_alerts:
        device = alert.device.name if alert.device else "IoT device"
        items.append(
            schemas.DashboardNotification(
                id=f"iot-{alert.id}",
                title=f"{device}: {alert.title}",
                body=alert.message,
                category="iot",
                severity=alert.severity or "info",
                action_label="Acknowledge",
                action_payload={"alert_id": alert.id, "device_id": alert.device_id},
                created_at=alert.created_at or now,
            )
        )

    items.sort(key=lambda n: n.created_at, reverse=True)
    return items[: max(1, min(limit, len(items)))]
@router.get("/transactions")
def get_user_transactions(db: Session = Depends(get_db)):
    """Get all transactions for the current user"""
    user_id = get_sample_user_id(db)
    if not user_id:
        return {"transactions": []}
    
    transactions = db.query(models.Transaction).filter(
        models.Transaction.user_id == user_id
    ).order_by(models.Transaction.date.desc()).all()
    
    return {"transactions": transactions}

@router.post("/transactions/create")
def create_transaction(transaction_data: dict, db: Session = Depends(get_db)):
    """Create a new transaction for the user"""
    user_id = get_sample_user_id(db)
    if not user_id:
        # Create user if doesn't exist
        result = create_sample_user_and_data(db)
        user_id = result["user_id"]
    
    transaction = models.Transaction(
        amount=transaction_data["amount"],
        description=transaction_data["description"],
        category=transaction_data.get("category"),
        date=datetime.fromisoformat(transaction_data.get("date", datetime.now().isoformat())),
        user_id=user_id
    )
    
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    
    return {"message": "Transaction created", "transaction": transaction}

@router.delete("/transactions/{transaction_id}")
def delete_transaction(transaction_id: int, db: Session = Depends(get_db)):
    """Delete a transaction"""
    user_id = get_sample_user_id(db)
    if not user_id:
        return {"error": "User not found"}
    
    transaction = db.query(models.Transaction).filter(
        models.Transaction.id == transaction_id,
        models.Transaction.user_id == user_id
    ).first()
    
    if not transaction:
        return {"error": "Transaction not found"}
    
    db.delete(transaction)
    db.commit()
    
    return {"message": "Transaction deleted"}

@router.get("/xai-insights")
def get_xai_insights(db: Session = Depends(get_db)):
    """
    Patentable Endpoint: Explainable AI insights for financial decisions
    """
    test_user_id = 1
    transactions = db.query(models.Transaction).filter(
        models.Transaction.user_id == test_user_id
    ).all()
    
    insights = []
    
    # Generate XAI insights for recent transactions
    for transaction in transactions[-5:]:  # Last 5 transactions
        insight = xai_explainer.generate_explanation(
            {
                "description": transaction.description,
                "amount": transaction.amount,
                "category": transaction.category,
                "date": transaction.date
            },
            transaction.category,
            0.85  # Example confidence
        )
        insights.append({
            "transaction_id": transaction.id,
            "amount": transaction.amount,
            "category": transaction.category,
            "insights": insight
        })
    
    return {"insights": insights}

# ========== IMPLEMENT MISSING FUNCTIONS ==========

def _analyze_monthly_trends(transactions: List[models.Transaction]) -> Dict[str, Any]:
    """Analyze monthly spending trends"""
    monthly_data = defaultdict(list)
    
    for transaction in transactions:
        if transaction.date:
            month_key = transaction.date.strftime("%Y-%m")
            monthly_data[month_key].append(transaction.amount)
    
    monthly_totals = {month: sum(amounts) for month, amounts in monthly_data.items()}
    
    return {
        "monthly_totals": monthly_totals,
        "average_monthly": statistics.mean(monthly_totals.values()) if monthly_totals else 0,
        "growth_rate": _calculate_growth_rate(monthly_totals),
        "trend": "increasing" if len(monthly_totals) > 1 and list(monthly_totals.values())[-1] > list(monthly_totals.values())[0] else "stable"
    }

def _get_detailed_category_analysis(transactions: List[models.Transaction]) -> Dict[str, Any]:
    """Get detailed category analysis with trends"""
    category_data = defaultdict(lambda: {"amounts": [], "dates": []})
    
    for transaction in transactions:
        category = transaction.category or "Uncategorized"
        category_data[category]["amounts"].append(transaction.amount)
        if transaction.date:
            category_data[category]["dates"].append(transaction.date)
    
    analysis = {}
    for category, data in category_data.items():
        amounts = data["amounts"]
        dates = data["dates"]
        
        analysis[category] = {
            "total_spent": sum(amounts),
            "transaction_count": len(amounts),
            "average_amount": statistics.mean(amounts) if amounts else 0,
            "frequency": _calculate_frequency(dates),
            "last_transaction": max(dates).isoformat() if dates else None,
            "trend": _analyze_category_trend(amounts, dates)
        }
    
    return analysis

def _predict_category_trends(transactions: List[models.Transaction]) -> Dict[str, Any]:
    """Predict future category spending trends"""
    category_data = defaultdict(list)
    
    for transaction in transactions:
        if transaction.date:
            category = transaction.category or "Uncategorized"
            month_key = transaction.date.strftime("%Y-%m")
            category_data[category].append((month_key, transaction.amount))
    
    predictions = {}
    for category, data in category_data.items():
        if len(data) >= 2:  # Need at least 2 data points for prediction
            # Simple linear prediction: average of last 3 months
            recent_data = data[-3:] if len(data) > 3 else data
            avg_amount = statistics.mean(amount for _, amount in recent_data)
            predictions[category] = {
                "predicted_amount": avg_amount,
                "confidence": 0.7,
                "based_on": f"{len(recent_data)} recent transactions"
            }
        else:
            predictions[category] = {
                "predicted_amount": 0,
                "confidence": 0.3,
                "based_on": "insufficient data"
            }
    
    return predictions

def _suggest_optimal_timing(transactions: List[models.Transaction]) -> Dict[str, Any]:
    """Suggest optimal timing for purchases based on spending patterns"""
    if not transactions:
        return {"suggestions": []}
    
    # Analyze spending patterns by day of week
    weekday_spending = {i: [] for i in range(7)}
    for transaction in transactions:
        if transaction.date:
            weekday_spending[transaction.date.weekday()].append(transaction.amount)
    
    # Find days with lowest spending (potential best days for purchases)
    weekday_avgs = {
        day: statistics.mean(amounts) if amounts else 0
        for day, amounts in weekday_spending.items()
    }
    
    best_days = sorted(weekday_avgs.items(), key=lambda x: x[1])[:2]
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    
    suggestions = []
    for day, avg in best_days:
        suggestions.append({
            "day": day_names[day],
            "reason": f"Historically lower spending on this day (avg: ₹{avg:.2f})",
            "confidence": 0.8 if avg > 0 else 0.5
        })
    
    return {"suggestions": suggestions}

def _calculate_growth_rate(monthly_totals: Dict[str, float]) -> float:
    """Calculate monthly growth rate"""
    if len(monthly_totals) < 2:
        return 0.0
    
    sorted_months = sorted(monthly_totals.items())
    current = sorted_months[-1][1]
    previous = sorted_months[-2][1]
    
    if previous == 0:
        return 0.0
    
    return ((current - previous) / previous) * 100

def _calculate_frequency(dates: List[datetime]) -> str:
    """Calculate transaction frequency"""
    if len(dates) < 2:
        return "insufficient data"
    
    sorted_dates = sorted(dates)
    time_diff = (sorted_dates[-1] - sorted_dates[0]).days
    frequency = len(dates) / (time_diff / 30) if time_diff > 0 else 0  # per month
    
    if frequency > 15:
        return "very frequent"
    elif frequency > 8:
        return "frequent"
    elif frequency > 3:
        return "moderate"
    else:
        return "infrequent"

def _analyze_category_trend(amounts: List[float], dates: List[datetime]) -> str:
    """Analyze trend for a category"""
    if len(amounts) < 2 or len(dates) < 2:
        return "insufficient data"
    
    # Simple trend analysis: compare first and last third of transactions
    third = len(amounts) // 3
    if third < 1:
        return "stable"
    
    early_avg = statistics.mean(amounts[:third])
    late_avg = statistics.mean(amounts[-third:])
    
    if late_avg > early_avg * 1.2:
        return "increasing"
    elif late_avg < early_avg * 0.8:
        return "decreasing"
    else:
        return "stable"

# ========== EXISTING FUNCTIONS ==========

def _analyze_categories(transactions: List[models.Transaction]) -> Dict[str, Any]:
    """Analyze spending by category"""
    category_totals = {}
    for transaction in transactions:
        category = transaction.category or "Uncategorized"
        if category not in category_totals:
            category_totals[category] = []
        category_totals[category].append(transaction.amount)
    
    return {
        "by_category": {
            category: {
                "total": sum(amounts),
                "count": len(amounts),
                "average": sum(amounts) / len(amounts) if amounts else 0,
                "percentage": (sum(amounts) / sum(sum(category_totals.values(), []))) * 100
            }
            for category, amounts in category_totals.items()
        },
        "top_categories": sorted(
            category_totals.items(),
            key=lambda x: sum(x[1]),
            reverse=True
        )[:3]
    }

def _analyze_spending_trends(transactions: List[models.Transaction]) -> Dict[str, Any]:
    """Analyze spending trends over time"""
    # Group by week
    weekly_data = {}
    for transaction in transactions:
        if transaction.date:
            week_key = transaction.date.strftime("%Y-W%U")
            if week_key not in weekly_data:
                weekly_data[week_key] = []
            weekly_data[week_key].append(transaction.amount)
    
    return {
        "weekly_trends": {
            week: sum(amounts) for week, amounts in weekly_data.items()
        },
        "average_weekly": statistics.mean([sum(amounts) for amounts in weekly_data.values()]) if weekly_data else 0
    }

def _generate_ai_insights(transactions: List[models.Transaction], category_stats: Dict) -> List[Dict]:
    """Generate AI-powered insights"""
    insights = []
    total_spent = sum(t.amount for t in transactions)
    
    # High spending alerts
    for category, data in category_stats["by_category"].items():
        if data["percentage"] > 30:  # More than 30% of spending
            insights.append({
                "type": "high_spending_alert",
                "category": category,
                "percentage": data["percentage"],
                "suggestion": f"Consider budgeting for {category} category"
            })
    
    # Frequency insights
    if len(transactions) > 20:  # If many transactions
        insights.append({
            "type": "frequency_alert",
            "count": len(transactions),
            "suggestion": "Review transaction frequency and consider consolidation"
        })
    
    return insights

def _analyze_weekly_patterns(transactions: List[models.Transaction]) -> Dict[str, Any]:
    """Analyze weekly spending patterns"""
    weekday_spending = {i: 0 for i in range(7)}
    for transaction in transactions:
        if transaction.date:
            weekday_spending[transaction.date.weekday()] += transaction.amount
    
    return {
        "by_weekday": weekday_spending,
        "most_active_day": max(weekday_spending.items(), key=lambda x: x[1])[0] if any(weekday_spending.values()) else None
    }

def _detect_anomalies(transactions: List[models.Transaction]) -> List[Dict]:
    """Detect spending anomalies"""
    amounts = [t.amount for t in transactions]
    if not amounts:
        return []
    
    mean = statistics.mean(amounts)
    stdev = statistics.stdev(amounts) if len(amounts) > 1 else 0
    
    anomalies = []
    for transaction in transactions:
        if stdev > 0 and abs(transaction.amount - mean) > 2 * stdev:
            anomalies.append({
                "transaction_id": transaction.id,
                "amount": transaction.amount,
                "deviation": (transaction.amount - mean) / stdev,
                "description": transaction.description
            })
    
    return anomalies

def _identify_savings_opportunities(transactions: List[models.Transaction]) -> List[Dict]:
    """Identify potential savings opportunities"""
    opportunities = []
    
    # Look for frequent small transactions that could be consolidated
    food_transactions = [t for t in transactions if t.category == "Food"]
    if len(food_transactions) > 10:
        total_food = sum(t.amount for t in food_transactions)
        opportunities.append({
            "type": "consolidation",
            "category": "Food",
            "transactions_count": len(food_transactions),
            "potential_savings": total_food * 0.15,  # 15% savings estimate
            "suggestion": "Meal planning could reduce food expenses"
        })
    
    return opportunities

def _predict_spending_trends(transactions: List[models.Transaction]) -> Dict[str, Any]:
    """Predict future spending trends"""
    # Simple prediction based on historical data
    weekly_trends = _analyze_spending_trends(transactions)["weekly_trends"]
    if weekly_trends:
        avg_weekly = sum(weekly_trends.values()) / len(weekly_trends)
        return {
            "predicted_weekly": avg_weekly,
            "predicted_monthly": avg_weekly * 4,
            "confidence": 0.7,
            "based_on": f"{len(weekly_trends)} weeks of data"
        }
    return {}

def _generate_budget_recommendations(transactions: List[models.Transaction]) -> List[Dict]:
    """Generate personalized budget recommendations"""
    category_stats = _analyze_categories(transactions)
    recommendations = []
    
    for category, data in category_stats["by_category"].items():
        recommendations.append({
            "category": category,
            "current_spending": data["total"],
            "recommended_budget": data["total"] * 0.9,  # 10% reduction
            "potential_savings": data["total"] * 0.1
        })
    
    return recommendations

def _get_time_period(transactions: List[models.Transaction]) -> str:
    """Get the time period covered by transactions"""
    if not transactions:
        return "No data"
    
    dates = [t.date for t in transactions if t.date]
    if dates:
        min_date = min(dates)
        max_date = max(dates)
        return f"{min_date.strftime('%b %d')} - {max_date.strftime('%b %d, %Y')}"
    return "Unknown"