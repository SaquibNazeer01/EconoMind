# app/services/email_service.py
import imaplib
import email
from email.header import decode_header
import re
from typing import List, Dict, Optional
from ..data_integration.enhanced_email_parser import email_parser  # Using enhanced parser with better product link detection
from ..utils.ocr_utils import extract_text_from_image_bytes

class EmailService:
    """Service for real email integration with Gmail/Outlook"""
    
    def __init__(self):
        self.imap_servers = {
            'gmail': 'imap.gmail.com',
            'outlook': 'imap-mail.outlook.com'
        }
    
    def connect_email(self, email_address: str, password: str, provider: str = 'gmail'):
        """Connect to email account"""
        try:
            imap_server = self.imap_servers.get(provider, 'imap.gmail.com')
            mail = imaplib.IMAP4_SSL(imap_server)
            mail.login(email_address, password)
            return mail
        except Exception as e:
            raise Exception(f"Email connection failed: {str(e)}")
    
    def fetch_receipt_emails(self, mail, limit: int = 10, db_session=None) -> List[Dict]:
        """Fetch recent receipt emails and auto-add products from orders"""
        try:
            mail.select('inbox')
            status, messages = mail.search(None, 'ALL')
            email_ids = messages[0].split()
            receipts = []
            for email_id in email_ids[-limit:]:  # Get recent emails
                status, msg_data = mail.fetch(email_id, '(RFC822)')
                for response in msg_data:
                    if isinstance(response, tuple):
                        msg = email.message_from_bytes(response[1])
                        subject = self._decode_subject(msg['Subject'])
                        # Check if it's a receipt email
                        if self._is_receipt_email(subject, msg):
                            receipt_data = self._parse_email_content(msg)
                            if receipt_data:
                                # Auto-add products if db_session is provided and items exist
                                if db_session and 'items' in receipt_data and receipt_data['items']:
                                    from .. import models
                                    for item in receipt_data['items']:
                                        prod = db_session.query(models.Product).filter(models.Product.name == item['name']).first()
                                        if not prod:
                                            new_prod = models.Product(
                                                name=item['name'],
                                                description=None,
                                                price=item.get('price')
                                            )
                                            db_session.add(new_prod)
                                    db_session.commit()
                                receipts.append(receipt_data)
            return receipts
        except Exception as e:
            raise Exception(f"Error fetching emails: {str(e)}")
    
    def _is_receipt_email(self, subject: str, msg) -> bool:
        """Check if email is a purchase receipt"""
        receipt_keywords = [
            'order', 'purchase', 'payment', 'invoice', 'receipt',
            'amazon', 'flipkart', 'swiggy', 'zomato', 'uber', 'ola'
        ]
        
        subject_lower = subject.lower()
        return any(keyword in subject_lower for keyword in receipt_keywords)
    
    def _parse_email_content(self, msg) -> Optional[Dict]:
        """Parse email content for transaction data"""
        try:
            # Extract email body and OCR text from image attachments
            body = ""
            ocr_texts = []
            if msg.is_multipart():
                for part in msg.walk():
                    content_type = part.get_content_type()
                    content_disposition = str(part.get("Content-Disposition"))
                    if content_type == "text/plain" and "attachment" not in content_disposition:
                        try:
                            body = part.get_payload(decode=True).decode()
                        except:
                            continue
                    # OCR for image attachments
                    if content_type.startswith("image/"):
                        try:
                            image_bytes = part.get_payload(decode=True)
                            ocr_text = extract_text_from_image_bytes(image_bytes)
                            if ocr_text:
                                ocr_texts.append(ocr_text)
                        except Exception as e:
                            print(f"OCR extraction error: {e}")
            else:
                try:
                    body = msg.get_payload(decode=True).decode()
                except:
                    body = msg.get_payload()
            # Combine body and OCR text
            full_body = body + "\n" + "\n".join(ocr_texts) if ocr_texts else body
            # Parse using our email parser
            return email_parser.parse_email_receipt(full_body)
        except Exception as e:
            print(f"Email content parse error: {e}")
            return None
    
    def _decode_subject(self, subject: str) -> str:
        """Decode email subject"""
        try:
            decoded = decode_header(subject)
            return ' '.join([str(t[0], t[1] or 'utf-8') if isinstance(t[0], bytes) else str(t[0]) 
                           for t in decoded])
        except:
            return subject or ""

# Singleton instance
email_service = EmailService()