# app/data_integration/notification_monitor.py
import json
import re
from typing import Dict, List, Optional
from datetime import datetime

class NotificationMonitor:
    """Patentable Component: Real-time notification monitoring for transaction alerts"""
    
    def __init__(self):
        self.bank_patterns = {
            'hdfc': r'hdfc|hdfc bank',
            'sbi': r'sbi|state bank',
            'icici': r'icici',
            'axis': r'axis'
        }
        
        self.transaction_patterns = [
            r'debited.*?₹(\d+\.?\d*)',
            r'paid.*?₹(\d+\.?\d*)',
            r'spent.*?₹(\d+\.?\d*)',
            r'transaction.*?₹(\d+\.?\d*)'
        ]
    
    def parse_notification(self, notification_text: str, app_name: str) -> Optional[Dict]:
        """
        Patentable Method: Extract transaction data from mobile/desktop notifications
        """
        try:
            text_lower = notification_text.lower()
            
            # Check if it's a transaction notification
            is_transaction = any(
                keyword in text_lower 
                for keyword in ['debited', 'paid', 'spent', 'transaction', 'purchase']
            )
            
            if not is_transaction:
                return None
            
            # Extract amount
            amount = self._extract_amount(notification_text)
            if not amount:
                return None
            
            # Extract merchant/vendor
            merchant = self._extract_merchant(notification_text)
            
            # Extract bank/account
            bank = self._identify_bank(notification_text, app_name)
            
            return {
                "amount": amount,
                "merchant": merchant,
                "bank": bank,
                "timestamp": datetime.now(),
                "source": "notification",
                "raw_text": notification_text,
                "confidence": 0.85
            }
            
        except Exception as e:
            print(f"Error parsing notification: {e}")
            return None
    
    def _extract_amount(self, text: str) -> Optional[float]:
        """Extract transaction amount from notification text"""
        for pattern in self.transaction_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    return float(match.group(1))
                except (ValueError, IndexError):
                    continue
        
        # Look for currency patterns
        currency_patterns = [
            r'₹\s*(\d+\.?\d*)',
            r'Rs\.?\s*(\d+\.?\d*)',
            r'INR\s*(\d+\.?\d*)'
        ]
        
        for pattern in currency_patterns:
            matches = re.findall(pattern, text)
            if matches:
                try:
                    return max(float(m) for m in matches)
                except ValueError:
                    continue
        
        return None
    
    def _extract_merchant(self, text: str) -> Optional[str]:
        """Extract merchant name from notification"""
        # Look for known merchants
        merchants = {
            'amazon': r'amazon|amzn',
            'flipkart': r'flipkart',
            'swiggy': r'swiggy',
            'zomato': r'zomato',
            'uber': r'uber',
            'ola': r'ola'
        }
        
        for merchant, pattern in merchants.items():
            if re.search(pattern, text, re.IGNORECASE):
                return merchant
        
        return None
    
    def _identify_bank(self, text: str, app_name: str) -> Optional[str]:
        """Identify bank from notification text or app name"""
        text_lower = text.lower()
        app_lower = app_name.lower()
        
        # Check app name first
        for bank, pattern in self.bank_patterns.items():
            if re.search(pattern, app_lower):
                return bank
        
        # Check notification text
        for bank, pattern in self.bank_patterns.items():
            if re.search(pattern, text_lower):
                return bank
        
        return None

# Singleton instance
notification_monitor = NotificationMonitor()