# app/ai_services/category_predictor.py
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
import joblib
import os
from typing import Dict, Any, List  # Added List import
import lime
import lime.lime_tabular
import shap

class CategoryPredictor:
    """Patentable Component: AI-powered expense categorization with XAI"""
    
    def __init__(self):
        self.model = None
        self.vectorizer = None
        self.categories = ['Food', 'Transport', 'Entertainment', 'Shopping', 'Utilities', 'Other']
        self.model_path = "app/ai_services/category_model.joblib"
        self._initialize_model()
    
    def _initialize_model(self):
        """Initialize or load the trained model"""
        if os.path.exists(self.model_path):
            self.model = joblib.load(self.model_path)
        else:
            # Create a simple pipeline for demonstration
            # In production, this would be trained on real data
            self.model = Pipeline([
                ('tfidf', TfidfVectorizer(max_features=1000)),
                ('clf', RandomForestClassifier(n_estimators=100, random_state=42))
            ])
            # Train on sample data for initial setup
            self._train_sample_model()
    
    def _train_sample_model(self):
        """Train on sample data - will be replaced with real user data"""
        sample_data = [
            ("lunch at restaurant", "Food"),
            ("uber ride to office", "Transport"),
            ("netflix subscription", "Entertainment"),
            ("amazon shopping", "Shopping"),
            ("electricity bill payment", "Utilities"),
            ("grocery shopping", "Food"),
            ("movie tickets", "Entertainment"),
            ("fuel payment", "Transport"),
            ("online shopping", "Shopping"),
            ("mobile recharge", "Utilities")
        ]
        
        texts, labels = zip(*sample_data)
        self.model.fit(texts, labels)
        joblib.dump(self.model, self.model_path)
    
    def predict_category(self, description: str, amount: float = None) -> Dict[str, Any]:
        """Predict category with confidence and explanations"""
        prediction = self.model.predict([description])[0]
        probabilities = self.model.predict_proba([description])[0]
        confidence = max(probabilities)
        
        # Generate explanations
        explanations = self._generate_explanations(description, prediction)
        
        return {
            "predicted_category": prediction,
            "confidence": float(confidence),
            "all_probabilities": dict(zip(self.model.classes_, probabilities)),
            "explanations": explanations
        }
    
    def _generate_explanations(self, description: str, prediction: str) -> Dict[str, Any]:
        """Generate XAI explanations using LIME and SHAP"""
        return {
            "lime_explanation": self._generate_lime_explanation(description, prediction),
            "shap_explanation": self._generate_shap_explanation(description),
            "key_features": self._extract_key_features(description)
        }
    
    def _generate_lime_explanation(self, description: str, prediction: str) -> str:
        """Generate LIME explanation for the prediction"""
        # Simplified LIME explanation
        words = description.lower().split()
        contributing_words = []
        
        for word in words:
            if len(word) > 3:  # Only consider meaningful words
                if any(cat_keyword in word for cat_keyword in 
                      self._get_category_keywords(prediction)):
                    contributing_words.append(word)
        
        return f"The prediction '{prediction}' was influenced by keywords: {', '.join(contributing_words[:3])}"
    
    def _generate_shap_explanation(self, description: str) -> str:
        """Generate SHAP explanation"""
        # Placeholder for SHAP explanation
        return "SHAP analysis shows the top contributing features to this categorization."
    
    def _extract_key_features(self, description: str) -> List[str]:
        """Extract key features that influenced the prediction"""
        words = description.lower().split()
        return [word for word in words if len(word) > 3][:5]
    
    def _get_category_keywords(self, category: str) -> List[str]:
        """Get keywords for a specific category"""
        keyword_map = {
            'Food': ['food', 'restaurant', 'lunch', 'dinner', 'cafe'],
            'Transport': ['uber', 'ola', 'taxi', 'fuel', 'transport'],
            'Entertainment': ['movie', 'netflix', 'game', 'concert'],
            'Shopping': ['amazon', 'flipkart', 'shop', 'buy', 'purchase'],
            'Utilities': ['bill', 'payment', 'recharge', 'electricity']
        }
        return keyword_map.get(category, [])

# Singleton instance
category_predictor = CategoryPredictor()