# app/ai_services/xai_explainer.py
from typing import Dict, Any, List  # Added List import
import numpy as np

class XAIExplainer:
    """Patentable Component: Unified XAI explanation framework for financial predictions"""
    
    def generate_explanation(self, 
                           transaction_data: Dict[str, Any], 
                           prediction: str,
                           confidence: float) -> Dict[str, Any]:
        """
        Generate comprehensive XAI explanations for financial decisions.
        This is the core patentable innovation.
        """
        
        return {
            "transaction_context": self._get_transaction_context(transaction_data),
            "prediction_explanation": self._explain_prediction(prediction, transaction_data),
            "confidence_analysis": self._analyze_confidence(confidence),
            "actionable_insights": self._generate_insights(transaction_data, prediction),
            "alternative_scenarios": self._suggest_alternatives(transaction_data)
        }
    
    def _get_transaction_context(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Provide context for the transaction"""
        return {
            "amount_context": self._analyze_amount_context(data.get('amount', 0)),
            "vendor_context": self._analyze_vendor_context(data.get('vendor')),
            "temporal_context": self._analyze_temporal_context(data.get('date'))
        }
    
    def _explain_prediction(self, prediction: str, data: Dict[str, Any]) -> str:
        """Explain why this category was chosen"""
        description = data.get('description', '').lower()
        
        explanation_parts = []
        
        # Amount-based reasoning
        amount = data.get('amount', 0)
        if amount > 100 and prediction == 'Shopping':
            explanation_parts.append("This was categorized as Shopping due to the higher transaction amount.")
        
        # Keyword-based reasoning
        keywords = {
            'Food': ['food', 'restaurant', 'cafe', 'lunch', 'dinner'],
            'Transport': ['uber', 'ola', 'taxi', 'fuel'],
            'Entertainment': ['movie', 'netflix', 'game']
        }
        
        for category, words in keywords.items():
            if prediction == category and any(word in description for word in words):
                explanation_parts.append(f"Keywords related to {category} were found in the description.")
        
        return " ".join(explanation_parts) or "Based on pattern analysis of similar transactions."
    
    def _analyze_confidence(self, confidence: float) -> Dict[str, Any]:
        """Analyze the confidence level of the prediction"""
        if confidence > 0.8:
            level = "high"
            meaning = "The system is very confident in this categorization."
        elif confidence > 0.6:
            level = "medium"
            meaning = "The system is fairly confident, but there's some ambiguity."
        else:
            level = "low"
            meaning = "The prediction has lower confidence. Manual review recommended."
        
        return {"level": level, "score": confidence, "meaning": meaning}
    
    def _generate_insights(self, data: Dict[str, Any], prediction: str) -> List[str]:
        """Generate actionable insights"""
        insights = []
        amount = data.get('amount', 0)
        
        if prediction == 'Food' and amount > 500:
            insights.append("This is a higher-than-average food expense. Consider meal planning.")
        
        if prediction == 'Shopping':
            insights.append("You might find better deals during seasonal sales.")
        
        return insights
    
    def _analyze_amount_context(self, amount: float) -> Dict[str, Any]:
        """Provide context for the transaction amount"""
        return {
            "amount": amount,
            "context": "average" if 100 <= amount <= 500 else ("high" if amount > 500 else "low"),
            "suggestion": "Consider budgeting for similar expenses" if amount > 300 else None
        }
    
    def _analyze_vendor_context(self, vendor: str) -> Dict[str, Any]:
        """Provide context about the vendor"""
        if not vendor:
            return {"known_vendor": False}
        
        vendor_info = {
            'amazon': {"type": "E-commerce", "suggestion": "Check for prime day deals"},
            'flipkart': {"type": "E-commerce", "suggestion": "Big Billion Days coming soon"},
            'swiggy': {"type": "Food Delivery", "suggestion": "Try cooking at home to save"},
            'zomato': {"type": "Food Delivery", "suggestion": "Look for restaurant discounts"}
        }
        
        return vendor_info.get(vendor, {"known_vendor": False, "type": "Unknown"})
    
    def _analyze_temporal_context(self, date: Any) -> Dict[str, Any]:
        """Provide temporal context"""
        return {
            "weekend": True if date and date.weekday() >= 5 else False,
            "suggestion": "Weekend expenses are typically higher for entertainment and dining"
        }
    
    def _suggest_alternatives(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Suggest alternative scenarios"""
        alternatives = []
        amount = data.get('amount', 0)
        
        if data.get('vendor') in ['swiggy', 'zomato']:
            alternatives.append({
                "scenario": "Cook at home",
                "estimated_savings": f"₹{amount * 0.6:.2f}",
                "confidence": "high"
            })
        
        if amount > 1000 and data.get('predicted_category') == 'Shopping':
            alternatives.append({
                "scenario": "Wait for sale season",
                "estimated_savings": f"₹{amount * 0.3:.2f}",
                "confidence": "medium"
            })
        
        return alternatives

# Singleton instance
xai_explainer = XAIExplainer()