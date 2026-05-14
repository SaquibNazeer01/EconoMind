import os
import base64
import email
import re
import json
from typing import List, Dict, Optional
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from datetime import datetime
import urllib.parse
import html
from bs4 import BeautifulSoup

class GmailService:
    """Service for Gmail integration and order fetching"""
    
    def __init__(self):
        self.scopes = ['https://www.googleapis.com/auth/gmail.readonly']
        self.redirect_uri = 'http://localhost:8000/auth/google/callback'
    
    def get_authorization_url(self) -> str:
        """Get OAuth2 authorization URL"""
        try:
            flow = Flow.from_client_config(
                {
                    "web": {
                        "client_id": os.getenv("GOOGLE_CLIENT_ID"),
                        "client_secret": os.getenv("GOOGLE_CLIENT_SECRET"),
                        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                        "token_uri": "https://oauth2.googleapis.com/token",
                        "redirect_uris": ["http://localhost:8000/auth/google/callback"]
                    }
                },
                scopes=self.scopes,
                redirect_uri=self.redirect_uri
            )
            
            auth_url, _ = flow.authorization_url(
                access_type='offline',
                include_granted_scopes='true',
                prompt='consent'
            )
            return auth_url
            
        except Exception as e:
            print(f"Error creating auth URL: {e}")
            return ""
    
    def exchange_code_for_token(self, code: str) -> Optional[Credentials]:
        """Exchange authorization code for tokens"""
        try:
            flow = Flow.from_client_config(
                {
                    "web": {
                        "client_id": os.getenv("GOOGLE_CLIENT_ID"),
                        "client_secret": os.getenv("GOOGLE_CLIENT_SECRET"),
                        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                        "token_uri": "https://oauth2.googleapis.com/token",
                        "redirect_uris": ["http://localhost:8000/auth/google/callback"]
                    }
                },
                scopes=self.scopes,
                redirect_uri=self.redirect_uri
            )
            
            flow.fetch_token(code=code)
            return flow.credentials
            
        except Exception as e:
            print(f"Error exchanging code for token: {e}")
            return None
    
    def get_service(self, credentials: Credentials):
        """Get Gmail service instance"""
        return build('gmail', 'v1', credentials=credentials)
    
    def fetch_order_emails(self, credentials: Credentials, max_results: int = 100) -> List[Dict]:
        """Fetch order confirmation emails from Gmail"""
        try:
            service = self.get_service(credentials)
            
            # Broader search query for Indian e-commerce
            query = ("(from:amazon OR from:flipkart OR from:myntra OR from:zomato OR from:swiggy OR "
                    "from:uber OR from:ola OR from:nykaa OR from:ajio OR from:bigbasket OR "
                    "from:dominos OR from:mcdonalds OR from:zepto OR from:blinkit OR "
                    "from:bookmyshow OR from:makemytrip OR from:goibibo OR from:rapido OR "
                    "from:snapdeal OR from:paytmmall) "
                    "(subject:order OR subject:confirmation OR subject:receipt OR "
                    "subject:purchase OR subject:payment OR subject:invoice OR subject:bill)")
            
            print(f"🔍 Searching Gmail with query: {query}")
            print(f"📧 Max results: {max_results}")
            
            results = service.users().messages().list(
                userId='me',
                q=query,
                maxResults=max_results
            ).execute()
            
            messages = results.get('messages', [])
            print(f"📧 Found {len(messages)} potential order emails")
            
            orders = []
            
            for i, message in enumerate(messages):
                print(f"📨 Processing email {i+1}/{len(messages)}")
                
                try:
                    msg = service.users().messages().get(
                        userId='me', 
                        id=message['id'],
                        format='raw'
                    ).execute()
                    
                    # Parse email content with enhanced details
                    order_data = self._parse_email_message(msg)
                    if order_data:
                        print(f"   ✅ Successfully parsed order: ₹{order_data['amount']} from {order_data['vendor']}")
                        orders.append(order_data)
                    else:
                        print(f"   ❌ Could not parse as order")
                        
                except Exception as e:
                    print(f"   ⚠️ Error processing email: {e}")
                    continue
            
            print(f"🎯 Total orders parsed: {len(orders)}")
            return orders
            
        except HttpError as error:
            print(f"❌ Gmail API error: {error}")
            return []
        except Exception as e:
            print(f"❌ Error fetching emails: {e}")
            return []

    def fetch_offer_emails(self, credentials: Credentials, max_results: int = 100) -> List[Dict]:
        """Fetch promotional/offer emails from Gmail for major Indian e-commerce platforms.

        Returns a lightweight list with vendor, subject, snippet, discount percent if detected,
        and basic keyword hints for interest detection.
        """
        try:
            service = self.get_service(credentials)
            # Broad offer/deal query across common vendors
            query = (
                "(from:amazon OR from:flipkart OR from:myntra OR from:ajio OR from:snapdeal OR from:croma OR from:reliancedigital) "
                "(subject:deal OR subject:offer OR subject:sale OR subject:discount OR subject:coupon OR subject:festival)"
            )

            results = service.users().messages().list(
                userId='me',
                q=query,
                maxResults=max_results
            ).execute()

            messages = results.get('messages', [])
            offers: List[Dict] = []
            for message in messages:
                try:
                    msg = service.users().messages().get(userId='me', id=message['id'], format='metadata', metadataHeaders=['Subject', 'From', 'Date']).execute()
                    headers = {h['name'].lower(): h['value'] for h in msg.get('payload', {}).get('headers', [])}
                    subject = headers.get('subject', '')
                    from_header = headers.get('from', '')
                    date = headers.get('date', '')
                    snippet = msg.get('snippet', '') or ''
                    vendor = self._identify_vendor(subject, from_header, snippet) or 'unknown'
                    # Extract discount percent if present in subject/snippet
                    pct = None
                    m = re.search(r"(\d{1,3})\s*%\s*(?:off|discount)", f"{subject} {snippet}", flags=re.IGNORECASE)
                    if m:
                        try:
                            pct = float(m.group(1))
                        except Exception:
                            pct = None
                    # Rough keyword hints from subject
                    words = re.findall(r"[A-Za-z]{3,}", subject.lower())
                    hints = list({w for w in words if len(w) >= 4})[:10]
                    offers.append({
                        'vendor': vendor,
                        'subject': subject,
                        'snippet': snippet,
                        'discount_percent': pct,
                        'keywords': hints,
                        'source': 'gmail',
                        'date': date,
                    })
                except Exception:
                    continue
            return offers
        except HttpError as error:
            print(f"❌ Gmail API error (offers): {error}")
            return []
        except Exception as e:
            print(f"❌ Error fetching offer emails: {e}")
            return []
    
    def _parse_email_message(self, msg: Dict) -> Optional[Dict]:
        """Parse raw email message with better error handling"""
        try:
            # Decode raw email with error handling
            msg_str = base64.urlsafe_b64decode(msg['raw'])
            
            # Try multiple encodings
            encodings = ['utf-8', 'latin-1', 'iso-8859-1']
            decoded_body = None
            
            for encoding in encodings:
                try:
                    decoded_body = msg_str.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            
            if not decoded_body:
                # If all encodings fail, use replace strategy
                decoded_body = msg_str.decode('utf-8', errors='replace')
            
            mime_msg = email.message_from_string(decoded_body)
            
            # Extract email content
            subject = self._get_header(mime_msg, 'Subject')
            from_header = self._get_header(mime_msg, 'From')
            body = self._get_email_body(mime_msg)
            
            # Parse with enhanced logic
            return self._parse_email_content(subject, from_header, body)
            
        except Exception as e:
            print(f"Error parsing email: {e}")
            return None
    
    def _parse_email_content(self, subject: str, from_header: str, body: str) -> Optional[Dict]:
        """Enhanced email parsing with detailed order information"""
        content = f"{subject} {from_header} {body}".lower()
        
        # Identify vendor
        vendor = self._identify_vendor(subject, from_header, body)
        if not vendor:
            return None
        
        # Extract amount
        amount = self._extract_amount(content)
        if not amount:
            return None
        
        # Extract detailed order information
        order_details = self._extract_order_details(content, vendor, body, subject)
        
        return {
            "vendor": vendor,
            "amount": amount,
            "order_id": order_details['order_id'],
            "order_date": order_details['order_date'],
            "items": order_details['items'],
            "discount": order_details['discount'],
            "shipping_charge": order_details['shipping_charge'],
            "tax_amount": order_details['tax_amount'],
            "payment_method": order_details['payment_method'],
            "delivery_date": order_details['delivery_date'],
            "subject": subject,
            "from_address": from_header,
            "source": "gmail",
            "confidence": 0.9,
            "raw_content": body[:1000] + "..." if len(body) > 1000 else body,
            "product_links": order_details['product_links'],
            "email_body_preview": body[:500] + "..." if len(body) > 500 else body
        }
    
    def _identify_vendor(self, subject: str, from_header: str, body: str) -> Optional[str]:
        """Identify vendor from email content"""
        content = f"{subject} {from_header} {body}".lower()
        
        vendor_patterns = {
            'amazon': [r'amazon', r'amzn'],
            'flipkart': [r'flipkart'],
            'myntra': [r'myntra'],
            'zomato': [r'zomato'],
            'swiggy': [r'swiggy'],
            'uber': [r'uber'],
            'ola': [r'ola'],
            'nykaa': [r'nykaa'],
            'ajio': [r'ajio'],
            'bigbasket': [r'bigbasket'],
            'dominos': [r'domino'],
            'mcdonalds': [r'mcdonald'],
            'zepto': [r'zepto'],
            'blinkit': [r'blinkit'],
            'bookmyshow': [r'bookmyshow'],
            'makemytrip': [r'makemytrip'],
            'goibibo': [r'goibibo'],
            'rapido': [r'rapido'],
            'snapdeal': [r'snapdeal'],
            'paytmmall': [r'paytmmall']
        }
        
        for vendor, patterns in vendor_patterns.items():
            for pattern in patterns:
                if re.search(pattern, content, re.IGNORECASE):
                    return vendor
        
        return None
    
    def _extract_amount(self, content: str) -> Optional[float]:
        """Extract amount from email content"""
        amount_patterns = [
            r'₹\s*(\d+[,\.]?\d*)',
            r'rs\.?\s*(\d+[,\.]?\d*)',
            r'inr\s*(\d+[,\.]?\d*)',
            r'total.*?₹\s*(\d+[,\.]?\d*)',
            r'amount.*?₹\s*(\d+[,\.]?\d*)',
            r'paid.*?₹\s*(\d+[,\.]?\d*)',
            r'(\d+[,\.]?\d*)\s*(?:rs|₹|inr)',
            r'grand total.*?₹\s*(\d+[,\.]?\d*)',
            r'order total.*?₹\s*(\d+[,\.]?\d*)'
        ]
        
        for pattern in amount_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                try:
                    # Clean amount (remove commas, convert to float)
                    amounts = [float(m.replace(',', '')) for m in matches]
                    # Return the largest amount (usually the total)
                    return max(amounts)
                except ValueError:
                    continue
        
        return None
    
    def _extract_order_id(self, content: str, vendor: str) -> Optional[str]:
        """Extract order ID from content"""
        patterns = [
            r'order\s*[#:]\s*([A-Z0-9\-]+)',
            r'order\s*id\s*[#:]\s*([A-Z0-9\-]+)',
            r'order\s*no\s*[#:]\s*([A-Z0-9\-]+)',
            r'#[:\s]*([A-Z0-9\-]+)',
            r'id\s*[#:]\s*([A-Z0-9\-]+)',
            r'reference\s*[#:]\s*([A-Z0-9\-])',
            r'txn\s*id\s*[#:]\s*([A-Z0-9\-]+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                return match.group(1)
        
        return f"{vendor.upper()}-UNKNOWN"
    
    def _extract_order_details(self, content: str, vendor: str, full_body: str, subject: str) -> Dict:
        """Extract comprehensive order details"""
        details = {
            'order_id': self._extract_order_id(content, vendor),
            'order_date': self._extract_order_date(content),
            'items': self._extract_detailed_items(full_body, vendor, subject),
            'discount': self._extract_discount(content),
            'shipping_charge': self._extract_shipping_charge(content),
            'tax_amount': self._extract_tax_amount(content),
            'payment_method': self._extract_payment_method(content),
            'delivery_date': self._extract_delivery_date(content),
            'product_links': self._extract_product_links(full_body, vendor)
        }
        return details
    
    def _extract_detailed_items(self, body: str, vendor: str, subject: str) -> List[Dict]:
        """Extract detailed item information using enhanced parsing"""
        return self._extract_product_details_from_email(body, vendor)
    
    def _extract_product_details_from_email(self, body: str, vendor: str) -> List[Dict]:
        """Extract comprehensive product details from email body"""
        products = []
        
        # Clean and decode HTML content
        try:
            # Decode HTML entities
            clean_body = html.unescape(body)
            # Remove excessive whitespace
            clean_body = re.sub(r'\s+', ' ', clean_body)
        except:
            clean_body = body
        
        # Enhanced patterns for different vendors
        vendor_patterns = {
            'amazon': [
                # Amazon patterns
                r'Item:\s*(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Qty:?\s*(\d+)\))?',
                r'Product:\s*(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Quantity:?\s*(\d+)\))?',
                r'(.+?)\s+-\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Qty:?\s*(\d+)\))?',
                r'Sold by:.+?Item:\s*(.+?)\s+₹\s*(\d+[,\.]?\d*)',
                r'<td[^>]*>(.+?)</td>\s*<td[^>]*>₹\s*(\d+[,\.]?\d*)',
                r'Product Name:\s*(.+?)\s+Price:\s*₹\s*(\d+[,\.]?\d*)'
            ],
            'flipkart': [
                # Flipkart patterns
                r'Product:\s*(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Quantity:?\s*(\d+)\))?',
                r'Item:\s*(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Qty:?\s*(\d+)\))?',
                r'(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Quantity:?\s*(\d+)\))?',
                r'([A-Za-z0-9\s\-\(\)]+)\s+₹(\d+)\s*\(Quantity:\s*(\d+)\)',
                r'([A-Za-z0-9\s\-\(\)]+)\s+₹\s*(\d+)\s*\(Qty:\s*(\d+)\)',
                r'([A-Za-z0-9\s\-\(\)]+)\s+Price:\s*₹\s*(\d+)',
                r'([A-Za-z0-9\s\-\(\)]+)\s+Amount:\s*₹\s*(\d+)',
                r'<div[^>]*class="[^"]*product[^"]*"[^>]*>(.+?)</div>\s*<div[^>]*class="[^"]*price[^"]*"[^>]*>₹\s*(\d+)'
            ],
            'myntra': [
                r'Product:\s*(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Qty:?\s*(\d+)\))?',
                r'Item:\s*(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Size:?.+?Qty:?\s*(\d+)\))?',
                r'<div[^>]*data-product-name="([^"]+)"[^>]*>.+?₹\s*(\d+)'
            ],
            'zomato': [
                r'(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Qty:?\s*(\d+)\))?',
                r'Item:\s*(.+?)\s+₹\s*(\d+[,\.]?\d*)',
                r'<div[^>]*class="[^"]*item[^"]*"[^>]*>(.+?)</div>\s*<div[^>]*class="[^"]*price[^"]*"[^>]*>₹\s*(\d+)'
            ],
            'swiggy': [
                r'(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Qty:?\s*(\d+)\))?',
                r'Item:\s*(.+?)\s+₹\s*(\d+[,\.]?\d*)',
                r'<div[^>]*class="[^"]*item-name[^"]*"[^>]*>(.+?)</div>\s*<div[^>]*class="[^"]*item-price[^"]*"[^>]*>₹\s*(\d+)'
            ]
        }
        
        patterns = vendor_patterns.get(vendor, [r'(.+?)\s+₹\s*(\d+[,\.]?\d*)\s*(?:\(Qty:?\s*(\d+)\))?'])
        
        for pattern in patterns:
            matches = re.finditer(pattern, clean_body, re.IGNORECASE)
            for match in matches:
                try:
                    product_name = match.group(1).strip()
                    # Clean product name
                    product_name = re.sub(r'^\s*[-–—:\*]\s*', '', product_name)
                    product_name = re.sub(r'\s+', ' ', product_name)
                    
                    # Extract price
                    price_group = 2
                    if match.lastindex >= 2:
                        price_str = match.group(price_group).replace(',', '')
                        price = float(price_str)
                    else:
                        continue
                    
                    # Extract quantity
                    quantity = 1
                    if match.lastindex >= 3 and match.group(3):
                        quantity = int(match.group(3))
                    
                    # Extract additional details
                    product_details = self._extract_additional_product_details(clean_body, product_name, vendor)
                    
                    # Generate product link
                    product_link = self._generate_product_link(product_name, vendor)
                    
                    products.append({
                        "id": f"{vendor}-{hash(product_name)}-{datetime.now().timestamp()}",
                        "name": product_name,
                        "price": price,
                        "quantity": quantity,
                        "total": price * quantity,
                        "product_link": product_link,
                        "vendor": vendor,
                        "search_query": urllib.parse.quote_plus(product_name),
                        "category": self._categorize_product(product_name),
                        "source": "email",
                        "purchase_date": datetime.now().isoformat(),
                        "specifications": product_details.get('specifications', {}),
                        "seller_info": product_details.get('seller_info', ''),
                        "delivery_info": product_details.get('delivery_info', ''),
                        "warranty": product_details.get('warranty', ''),
                        "size": product_details.get('size', ''),
                        "color": product_details.get('color', ''),
                        "brand": product_details.get('brand', ''),
                        "model": product_details.get('model', ''),
                        "description": self._extract_product_description(clean_body, product_name),
                        "email_extract": clean_body[:500] + "..." if len(clean_body) > 500 else clean_body
                    })
                    
                except (ValueError, IndexError, AttributeError) as e:
                    print(f"Error extracting product details: {e}")
                    continue
        
        return products
    
    def _extract_product_description(self, body: str, product_name: str) -> str:
        """Extract product description from email content"""
        try:
            # Look for description near the product name
            patterns = [
                rf"{re.escape(product_name)}[^\.]+\.\s*([^\.]+\.)",
                rf"{re.escape(product_name)}.*?-\s*(.+?)(?:\n|\.|$)",
                rf"Item:\s*{re.escape(product_name)}\s*Description:\s*(.+?)(?:\n|$)"
            ]
            
            for pattern in patterns:
                match = re.search(pattern, body, re.IGNORECASE)
                if match and match.group(1):
                    description = match.group(1).strip()
                    if len(description) > 10:  # Minimum meaningful description length
                        return description
            
            # Fallback: return first sentence after product name
            name_pattern = rf"{re.escape(product_name)}(.+?)(?:\n\n|\n\s*\n|$)"
            match = re.search(name_pattern, body, re.IGNORECASE | re.DOTALL)
            if match and match.group(1):
                context = match.group(1).strip()
                # Extract first meaningful sentence
                sentences = re.split(r'[.!?]+', context)
                for sentence in sentences:
                    sentence = sentence.strip()
                    if len(sentence) > 20 and not any(x in sentence.lower() for x in ['price', '₹', 'rs', 'quantity']):
                        return sentence + '.'
            
            return "No description available"
        except:
            return "Description extraction failed"
    
    def _extract_additional_product_details(self, body: str, product_name: str, vendor: str) -> Dict:
        """Extract additional product specifications and details"""
        details = {
            'specifications': {},
            'seller_info': '',
            'delivery_info': '',
            'warranty': '',
            'size': '',
            'color': '',
            'brand': '',
            'model': ''
        }
        
        # Extract brand
        brand_patterns = [r'Brand:\s*(.+?)(?:\n|$)',
                         r'brand:\s*(.+?)(?:\n|$)',
                         r'Manufacturer:\s*(.+?)(?:\n|$)']
        for pattern in brand_patterns:
            match = re.search(pattern, body, re.IGNORECASE)
            if match:
                details['brand'] = match.group(1).strip()
                break
        
        # Extract model
        model_patterns = [r'Model:\s*(.+?)(?:\n|$)',
                         r'model:\s*(.+?)(?:\n|$)',
                         r'Model Number:\s*(.+?)(?:\n|$)']
        for pattern in model_patterns:
            match = re.search(pattern, body, re.IGNORECASE)
            if match:
                details['model'] = match.group(1).strip()
                break
        
        # Extract size/color
        size_color_patterns = [
            r'Size:\s*(.+?)(?:\n|$)',
            r'Color:\s*(.+?)(?:\n|$)',
            r'Dimension:\s*(.+?)(?:\n|$)',
            r'Weight:\s*(.+?)(?:\n|$)'
        ]
        for pattern in size_color_patterns:
            match = re.search(pattern, body, re.IGNORECASE)
            if match:
                if 'size' in pattern.lower() and not details['size']:
                    details['size'] = match.group(1).strip()
                elif 'color' in pattern.lower() and not details['color']:
                    details['color'] = match.group(1).strip()
        
        # Extract seller information
        seller_patterns = [
            r'Sold by:\s*(.+?)(?:\n|$)',
            r'Seller:\s*(.+?)(?:\n|$)',
            r'Merchant:\s*(.+?)(?:\n|$)'
        ]
        for pattern in seller_patterns:
            match = re.search(pattern, body, re.IGNORECASE)
            if match:
                details['seller_info'] = match.group(1).strip()
                break
        
        # Extract delivery information
        delivery_patterns = [
            r'Delivery by:\s*(.+?)(?:\n|$)',
            r'Expected delivery:\s*(.+?)(?:\n|$)',
            r'Shipping:\s*(.+?)(?:\n|$)'
        ]
        for pattern in delivery_patterns:
            match = re.search(pattern, body, re.IGNORECASE)
            if match:
                details['delivery_info'] = match.group(1).strip()
                break
        
        # Extract warranty
        warranty_patterns = [
            r'Warranty:\s*(.+?)(?:\n|$)',
            r'Guarantee:\s*(.+?)(?:\n|$)',
            r'Return policy:\s*(.+?)(?:\n|$)'
        ]
        for pattern in warranty_patterns:
            match = re.search(pattern, body, re.IGNORECASE)
            if match:
                details['warranty'] = match.group(1).strip()
                break
        
        # Extract specifications (key-value pairs)
        spec_patterns = [
            r'(.+?):\s*(.+?)(?:\n|$)',
            r'(.+?)\s*-\s*(.+?)(?:\n|$)'
        ]
        
        for pattern in spec_patterns:
            matches = re.findall(pattern, body, re.IGNORECASE)
            for key, value in matches:
                key = key.strip().lower()
                value = value.strip()
                if key in ['color', 'size', 'weight', 'dimension', 'material', 'capacity']:
                    details['specifications'][key] = value
        
        return details
    
    def _generate_product_link(self, product_name: str, vendor: str) -> str:
        """Generate search link for product discount tracking"""
        vendor_domains = {
            'amazon': 'https://www.amazon.in/s?k=',
            'flipkart': 'https://www.flipkart.com/search?q=',
            'myntra': 'https://www.myntra.com/',
            'zomato': 'https://www.zomato.com/',
            'swiggy': 'https://www.swiggy.com/',
            'nykaa': 'https://www.nykaa.com/search?q=',
            'ajio': 'https://www.ajio.com/search?q=',
            'bigbasket': 'https://www.bigbasket.com/pd/'
        }
        
        base_url = vendor_domains.get(vendor, 'https://www.google.com/search?q=')
        encoded_name = urllib.parse.quote_plus(product_name)
        return f"{base_url}{encoded_name}"
    
    def _categorize_product(self, product_name: str) -> str:
        """Categorize product for AI analysis"""
        categories = {
            'electronics': ['phone', 'laptop', 'headphone', 'earphone', 'charger', 'cable', 'adapter', 'camera', 'tv', 'smartphone', 'tablet', 'watch'],
            'fashion': ['shirt', 'pant', 'dress', 'jeans', 'shoe', 'sandal', 'watch', 'bag', 'jewelry', 'accessory', 'top', 'skirt', 'jacket'],
            'food': ['pizza', 'burger', 'biryani', 'noodles', 'rice', 'curry', 'bread', 'meal', 'food', 'chicken', 'mutton', 'vegetable'],
            'groceries': ['milk', 'bread', 'egg', 'fruit', 'vegetable', 'rice', 'wheat', 'grocery', 'pulse', 'oil', 'spice'],
            'home': ['furniture', 'sofa', 'table', 'chair', 'bed', 'mat', 'curtain', 'decor', 'light', 'lamp', 'cushion'],
            'beauty': ['cream', 'lotion', 'shampoo', 'conditioner', 'makeup', 'lipstick', 'cosmetic', 'perfume', 'serum', 'moisturizer'],
            'books': ['book', 'novel', 'textbook', 'magazine', 'journal', 'notebook'],
            'sports': ['sport', 'equipment', 'ball', 'racket', 'fitness', 'gym', 'yoga', 'cycle'],
            'toys': ['toy', 'game', 'play', 'doll', 'car', 'robot', 'puzzle']
        }
        
        product_lower = product_name.lower()
        for category, keywords in categories.items():
            if any(keyword in product_lower for keyword in keywords):
                return category
        return 'other'
    
    def _extract_product_links(self, body: str, vendor: str) -> List[Dict]:
        """Extract product links from email body"""
        links = []
        url_pattern = r'https?://[^\s<>"]+|www\.[^\s<>"]+'
        
        # Vendor-specific domain patterns
        vendor_domains = {
            'amazon': ['amazon', 'amzn'],
            'flipkart': ['flipkart'],
            'myntra': ['myntra'],
            'zomato': ['zomato'],
            'swiggy': ['swiggy'],
            'nykaa': ['nykaa'],
            'ajio': ['ajio']
        }
        
        matches = re.finditer(url_pattern, body)
        for match in matches:
            url = match.group()
            
            # Check if it's a product link
            is_product_link = any(x in url.lower() for x in [
                'product', 'item', 'view', 'detail', 'pd', 'dp', 
                'prodid', 'pid', 'sku', 'asin', 'itemid'
            ])
            
            # Check if it belongs to the current vendor
            is_vendor_link = any(domain in url.lower() for domain in vendor_domains.get(vendor, []))
            
            if is_product_link or is_vendor_link:
                links.append({
                    "url": url,
                    "vendor": vendor,
                    "type": "product_link",
                    "is_direct": is_product_link
                })
        
        return links
    
    def _extract_discount(self, content: str) -> float:
        """Extract discount amount"""
        discount_patterns = [
            r'discount.*?₹\s*(\d+[,\.]?\d*)',
            r'savings.*?₹\s*(\d+[,\.]?\d*)',
            r'offer.*?₹\s*(\d+[,\.]?\d*)',
            r'coupon.*?₹\s*(\d+[,\.]?\d*)',
            r'promo.*?₹\s*(\d+[,\.]?\d*)',
            r'you saved.*?₹\s*(\d+[,\.]?\d*)'
        ]
        
        for pattern in discount_patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                try:
                    return float(match.group(1).replace(',', ''))
                except ValueError:
                    continue
        return 0.0
    
    def _extract_shipping_charge(self, content: str) -> float:
        """Extract shipping charges"""
        shipping_patterns = [
            r'shipping.*?₹\s*(\d+[,\.]?\d*)',
            r'delivery.*?₹\s*(\d+[,\.]?\d*)',
            r'ship.*?charges.*?₹\s*(\d+[,\.]?\d*)',
            r'packing.*?charges.*?₹\s*(\d+[,\.]?\d*)'
        ]
        
        for pattern in shipping_patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                try:
                    return float(match.group(1).replace(',', ''))
                except ValueError:
                    continue
        return 0.0
    
    def _extract_tax_amount(self, content: str) -> float:
        """Extract tax amount"""
        tax_patterns = [
            r'tax.*?₹\s*(\d+[,\.]?\d*)',
            r'gst.*?₹\s*(\d+[,\.]?\d*)',
            r'vat.*?₹\s*(\d+[,\.]?\d*)',
            r'cgst.*?₹\s*(\d+[,\.]?\d*)',
            r'sgst.*?₹\s*(\d+[,\.]?\d*)'
        ]
        
        for pattern in tax_patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                try:
                    return float(match.group(1).replace(',', ''))
                except ValueError:
                    continue
        return 0.0
    
    def _extract_payment_method(self, content: str) -> str:
        """Extract payment method"""
        payment_patterns = {
            'credit card': r'credit\s*card',
            'debit card': r'debit\s*card',
            'upi': r'upi|phonepay|gpay|paytm|google pay',
            'net banking': r'net\s*banking',
            'cash': r'cash\s*on\s*delivery|cod',
            'wallet': r'wallet|paytm|amazonpay|phonepe'
        }
        
        for method, pattern in payment_patterns.items():
            if re.search(pattern, content, re.IGNORECASE):
                return method
        return 'Unknown'
    
    def _extract_delivery_date(self, content: str) -> str:
        """Extract delivery date"""
        date_patterns = [
            r'delivery.*?by.*?(\d{1,2}\s+\w+\s+\d{4})',
            r'expected.*?delivery.*?(\d{1,2}\s+\w+\s+\d{4})',
            r'arriving.*?by.*?(\d{1,2}\s+\w+\s+\d{4})',
            r'(\d{1,2}\s+\w+\s+\d{4}).*?delivery',
            r'estimated.*?delivery.*?(\d{1,2}\s+\w+\s+\d{4})'
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                return match.group(1)
        return 'Not specified'
    
    def _extract_order_date(self, content: str) -> str:
        """Extract order date"""
        date_patterns = [
            r'order.*?date.*?(\d{1,2}\s+\w+\s+\d{4})',
            r'date.*?of.*?order.*?(\d{1,2}\s+\w+\s+\d{4})',
            r'ordered.*?on.*?(\d{1,2}\s+\w+\s+\d{4})',
            r'(\d{1,2}\s+\w+\s+\d{4}).*?order',
            r'order.*?placed.*?on.*?(\d{1,2}\s+\w+\s+\d{4})'
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                return match.group(1)
        return 'Not specified'
    
    def _get_header(self, msg, header_name: str) -> str:
        """Get email header"""
        return msg.get(header_name, '')
    
    def _get_email_body(self, msg) -> str:
        """Extract email body text with better encoding handling"""
        body = ""
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                content_disposition = str(part.get("Content-Disposition"))
                
                if content_type == "text/plain" and "attachment" not in content_disposition:
                    try:
                        payload = part.get_payload(decode=True)
                        # Try multiple encodings
                        for encoding in ['utf-8', 'latin-1', 'iso-8859-1']:
                            try:
                                body = payload.decode(encoding)
                                break
                            except UnicodeDecodeError:
                                continue
                        if not body:
                            body = payload.decode('utf-8', errors='replace')
                        break
                    except:
                        continue
        else:
            try:
                payload = msg.get_payload(decode=True)
                for encoding in ['utf-8', 'latin-1', 'iso-8859-1']:
                    try:
                        body = payload.decode(encoding)
                        break
                    except UnicodeDecodeError:
                        continue
                if not body:
                    body = payload.decode('utf-8', errors='replace')
            except:
                body = msg.get_payload()
        
        return body

    def _extract_html_content(self, msg) -> str:
        """Extract HTML content from email for better parsing"""
        html_body = ""
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                content_disposition = str(part.get("Content-Disposition"))
                
                if content_type == "text/html" and "attachment" not in content_disposition:
                    try:
                        payload = part.get_payload(decode=True)
                        # Try multiple encodings
                        for encoding in ['utf-8', 'latin-1', 'iso-8859-1']:
                            try:
                                html_body = payload.decode(encoding)
                                break
                            except UnicodeDecodeError:
                                continue
                        if not html_body:
                            html_body = payload.decode('utf-8', errors='replace')
                        break
                    except:
                        continue
        else:
            if msg.get_content_type() == "text/html":
                try:
                    payload = msg.get_payload(decode=True)
                    for encoding in ['utf-8', 'latin-1', 'iso-8859-1']:
                        try:
                            html_body = payload.decode(encoding)
                            break
                        except UnicodeDecodeError:
                            continue
                    if not html_body:
                        html_body = payload.decode('utf-8', errors='replace')
                except:
                    html_body = msg.get_payload()
        
        return html_body

    def _parse_html_email(self, html_content: str) -> Dict:
        """Parse HTML email content for better product extraction"""
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Remove scripts and styles
            for script in soup(["script", "style"]):
                script.decompose()
            
            # Extract text content
            text = soup.get_text()
            
            # Extract product tables
            products = []
            tables = soup.find_all('table')
            
            for table in tables:
                # Look for product rows
                rows = table.find_all('tr')
                for row in rows:
                    cells = row.find_all('td')
                    if len(cells) >= 2:
                        product_name = cells[0].get_text().strip()
                        price_text = cells[1].get_text().strip()
                        
                        # Extract price from text
                        price_match = re.search(r'₹\s*(\d+[,\.]?\d*)', price_text)
                        if price_match and product_name:
                            try:
                                price = float(price_match.group(1).replace(',', ''))
                                products.append({
                                    'name': product_name,
                                    'price': price,
                                    'quantity': 1,
                                    'source': 'html_table'
                                })
                            except ValueError:
                                continue
            
            return {
                'text_content': text,
                'products': products,
                'has_html': True
            }
            
        except Exception as e:
            print(f"Error parsing HTML email: {e}")
            return {'text_content': '', 'products': [], 'has_html': False}

    def _enhance_product_extraction(self, body: str, html_content: str, vendor: str) -> List[Dict]:
        """Combine text and HTML parsing for better product extraction"""
        products = []
        
        # First try HTML parsing
        if html_content:
            html_result = self._parse_html_email(html_content)
            products.extend(html_result['products'])
        
        # Then try text parsing
        text_products = self._extract_product_details_from_email(body, vendor)
        products.extend(text_products)
        
        # Remove duplicates
        unique_products = []
        seen_names = set()
        
        for product in products:
            if product['name'] not in seen_names:
                seen_names.add(product['name'])
                unique_products.append(product)
        
        return unique_products

# Singleton instance
gmail_service = GmailService()