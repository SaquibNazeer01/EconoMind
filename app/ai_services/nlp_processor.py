# app/ai_services/nlp_processor.py
import spacy
import re
from typing import Dict, List, Optional  # Added Optional import
import datetime

class NLPProcessor:
    """Patentable Component: Advanced NLP for financial transaction parsing"""
    
    def __init__(self):
        self.nlp = spacy.load("en_core_web_sm")
        self.vendor_patterns = {
            'amazon': r'amazon|amzn',
            'flipkart': r'flipkart',
            'swiggy': r'swiggy',
            'zomato': r'zomato',
            'uber': r'uber',
            'ola': r'ola',
            'netflix': r'netflix',
            'spotify': r'spotify'
        }
        
        self.category_keywords = {
            'Food': ['restaurant', 'cafe', 'food', 'lunch', 'dinner', 'breakfast', 'pizza', 'burger'],
            'Groceries': ['grocery', 'supermarket', 'vegetables', 'fruits', 'milk', 'bread'],
            'Transport': ['uber', 'ola', 'taxi', 'fuel', 'petrol', 'diesel', 'metro', 'bus'],
            'Entertainment': ['movie', 'netflix', 'spotify', 'concert', 'game'],
            'Shopping': ['amazon', 'flipkart', 'shopping', 'clothes', 'electronics'],
            'Utilities': ['electricity', 'water', 'internet', 'mobile', 'bill']
        }
    
    def extract_transaction_details(self, description: str) -> Dict:
        """
        Patentable Method: Extracts structured information from transaction descriptions
        using combined rule-based and ML approaches.
        """
        doc = self.nlp(description.lower())
        
        # Extract amount (if mentioned)
        amount = self._extract_amount(description)
        
        # Identify vendor
        vendor = self._identify_vendor(description)
        
        # Extract date references
        date_info = self._extract_date_references(description)
        
        # Preliminary category suggestion
        preliminary_category = self._suggest_category(description)
        
        return {
            "original_description": description,
            "cleaned_description": description.lower(),
            "amount_mentioned": amount,
            "vendor": vendor,
            "date_references": date_info,
            "preliminary_category": preliminary_category,
            "key_entities": [ent.text for ent in doc.ents]
        }
    
    def _extract_amount(self, text: str) -> Optional[float]:
        """Extract monetary amounts from text"""
        patterns = [
            r'rs\.?\s*(\d+(?:\.\d{2})?)',
            r'₹\s*(\d+(?:\.\d{2})?)',
            r'inr\s*(\d+(?:\.\d{2})?)',
            r'(\d+(?:\.\d{2})?)\s*(?:rs|₹|inr)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text.lower())
            if match:
                try:
                    return float(match.group(1))
                except ValueError:
                    continue
        return None
    
    def _identify_vendor(self, text: str) -> Optional[str]:
        """Identify vendor from text patterns"""
        text_lower = text.lower()
        for vendor, pattern in self.vendor_patterns.items():
            if re.search(pattern, text_lower):
                return vendor
        return None
    
    def _extract_date_references(self, text: str) -> List[str]:
        """Extract date-related information"""
        doc = self.nlp(text)
        dates = []
        for ent in doc.ents:
            if ent.label_ in ["DATE", "TIME"]:
                dates.append(ent.text)
        return dates
    
    def _suggest_category(self, text: str) -> Optional[str]:
        """Rule-based category suggestion"""
        text_lower = text.lower()
        for category, keywords in self.category_keywords.items():
            if any(keyword in text_lower for keyword in keywords):
                return category
        return "Other"

# Singleton instance
nlp_processor = NLPProcessor()