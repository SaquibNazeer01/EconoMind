# app/services/notification_service.py
import requests
import json
from typing import List, Dict, Optional
from twilio.rest import Client
from ..data_integration.notification_monitor import notification_monitor

class NotificationService:
    """Service for real notifications and alerts"""
    
    def __init__(self):
        self.twilio_client = None
        self.sms_enabled = False
    
    def initialize_twilio(self, account_sid: str, auth_token: str, phone_number: str):
        """Initialize Twilio for SMS notifications"""
        try:
            self.twilio_client = Client(account_sid, auth_token)
            self.twilio_phone = phone_number
            self.sms_enabled = True
            return True
        except Exception as e:
            print(f"Twilio initialization failed: {e}")
            return False
    
    def send_sms_alert(self, to_number: str, message: str) -> bool:
        """Send SMS alert to user"""
        if not self.sms_enabled or not self.twilio_client:
            return False
        
        try:
            message = self.twilio_client.messages.create(
                body=message,
                from_=self.twilio_phone,
                to=to_number
            )
            return True
        except Exception as e:
            print(f"SMS sending failed: {e}")
            return False
    
    def send_offer_alert(self, user_phone: str, offer: Dict) -> bool:
        """Send personalized offer alert"""
        message = f"🎯 EconoMind Offer Alert!\n\n{offer['title']}\nDiscount: {offer['discount']}\nValid until: {offer['valid_until'][:10]}\n\n{offer.get('description', '')}"
        return self.send_sms_alert(user_phone, message)
    
    def send_spending_alert(self, user_phone: str, transaction: Dict) -> bool:
        """Send spending alert"""
        message = f"💳 Transaction Alert!\n\nAmount: ₹{transaction['amount']}\nCategory: {transaction['category']}\nDescription: {transaction['description']}\n\nView insights in your EconoMind dashboard."
        return self.send_sms_alert(user_phone, message)

# Singleton instance
notification_service = NotificationService()