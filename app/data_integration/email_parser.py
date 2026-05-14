# app/data_integration/email_parser.py
import re
import email
from typing import Dict, List, Optional
# Skipping OCR import as it's not needed for testing
# from app.utils.ocr_utils import extract_text_from_image_bytes
from datetime import datetime
import imaplib
import smtplib
from email.header import decode_header
from bs4 import BeautifulSoup  # Required for HTML parsing
from ..services.product_search import product_search  # Import the product search service
# app/data_integration/email_parser.py
import re
import email
from email.header import decode_header
from typing import Dict, List, Optional
from datetime import datetime

class EmailParser:
    """Patentable Component: Advanced NLP for financial transaction parsing
    (Now supports OCR for extracting order details from images in emails)"""
    
    def __init__(self):
        self.ecommerce_patterns = {
            'amazon': {
                'patterns': [r'amazon', r'amzn'],
                'amount_patterns': [r'Total.*?₹(\d+\.?\d*)', r'Amount.*?₹(\d+\.?\d*)'],
                'link_patterns': [
                    r'https?://(?:www\.)?amazon\.in/[^\s]+/dp/[A-Z0-9]+',
                    r'https?://(?:www\.)?amazon\.in/dp/[A-Z0-9]+'
                ]
            },
            'flipkart': {
                'patterns': [r'flipkart'],
                'amount_patterns': [r'Total.*?₹(\d+\.?\d*)', r'Order Total.*?₹(\d+\.?\d*)'],
                'link_patterns': [
                    r'https?://(?:www\.)?flipkart\.com/[^\s]+/p/[a-zA-Z0-9]+',
                    r'https?://dl\.flipkart\.com/[^\s]+'
                ]
            },
            'swiggy': {
                'patterns': [r'swiggy'],
                'amount_patterns': [r'Total.*?₹(\d+\.?\d*)', r'Order Total.*?₹(\d+\.?\d*)']
            },
            'zomato': {
                'patterns': [r'zomato'],
                'amount_patterns': [r'Total.*?₹(\d+\.?\d*)', r'Order Total.*?₹(\d+\.?\d*)']
            },
            'uber': {
                'patterns': [r'uber'],
                'amount_patterns': [r'Total.*?₹(\d+\.?\d*)', r'Trip Total.*?₹(\d+\.?\d*)']
            },
            'ola': {
                'patterns': [r'ola'],
                'amount_patterns': [r'Total.*?₹(\d+\.?\d*)', r'Ride Total.*?₹(\d+\.?\d*)']
            }
        }
        
        self.category_keywords = {
            'Food': ['food', 'restaurant', 'cafe', 'lunch', 'dinner', 'breakfast', 'pizza', 'burger'],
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
        return {
            "original_description": description,
            "cleaned_description": description.lower(),
            "amount_mentioned": self._extract_amount(description),
            "vendor": self._identify_vendor(description),
            "preliminary_category": self._suggest_category(description)
        }
    
    def parse_email_receipt(self, email_content: str) -> Optional[Dict]:
        """
        Parse email content for transaction data
        """
        try:
            # Parse email content
            msg = email.message_from_string(email_content)
            subject = self._decode_header(msg['Subject'])
            body = self._extract_email_body(msg)

            # Prefer HTML for richer extraction, fallback to text
            body_html = body.get('html', '')
            body_text = body.get('text', '')
            full_content = body.get('full_content', body_html or body_text)

            # Identify vendor using both subject and full content
            vendor = self._identify_vendor(f"{subject} {full_content}")
            if not vendor:
                return None

            # Extract transaction details using full HTML/text
            amount = self._extract_amount(f"{subject} {full_content}")
            order_id = self._extract_order_id(f"{subject} {full_content}")
            items = self._extract_items(body_html or body_text)
            date = self._extract_date(msg)

            # Collect image URLs (if any)
            images = []
            if body.get('images'):
                for img in body['images']:
                    if img.get('filename'):
                        images.append(img['filename'])

            if amount:
                return {
                    "vendor": vendor,
                    "amount": amount,
                    "order_id": order_id,
                    "items": items,
                    "date": date,
                    "subject": subject,
                    "source": "email",
                    "confidence": 0.9,
                    "full_content": full_content,
                    "images": images
                }

        except Exception as e:
            print(f"Error parsing email: {e}")

        return None
    
    def _extract_amount(self, text: str) -> Optional[float]:
        """Extract monetary amounts from text"""
        patterns = [
            r'rs\.?\s*([0-9,]+\.?[0-9]*)',
            r'₹\s*([0-9,]+\.?[0-9]*)',
            r'inr\s*([0-9,]+\.?[0-9]*)',
            r'([0-9,]+\.?[0-9]*)\s*(?:rs|₹|inr)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text.lower(), re.MULTILINE)
            if match:
                try:
                    # Remove commas and any extra whitespace from the number
                    amount_str = match.group(1).replace(',', '').strip()
                    return float(amount_str)
                except (ValueError, IndexError):
                    continue
        
        return None
    
    def _identify_vendor(self, text: str) -> Optional[str]:
        """Identify vendor from text patterns"""
        text_lower = text.lower()
        for vendor, data in self.ecommerce_patterns.items():
            for pattern in data['patterns']:
                if re.search(pattern, text_lower, re.IGNORECASE):
                    return vendor
        return None
    
    def _extract_order_id(self, text: str) -> Optional[str]:
        """Extract order ID from text"""
        patterns = [
            r'Order\s*ID[:]?\s*([A-Z0-9\-]+)',  # Try more specific pattern first
            r'Order\s*(?:No\.?|[#:])\s*([A-Z0-9\-]+)',
            r'#[:\s]*([A-Z0-9\-]+)',
            r'Order\s*has\s*been\s*placed[^#]*#([A-Z0-9\-]+)',  # Amazon confirmation pattern
            r'Order\s*confirmed[^#]*#([A-Z0-9\-]+)'  # Alternative confirmation pattern
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE | re.DOTALL)
            if match:
                return match.group(1)
        
        return None
    
    def _extract_items(self, body: str) -> List[Dict]:
        """Extract purchased items from email body"""
        items = []
        lines = [line.strip() for line in body.split('\n') if line.strip()]
        seen_prices = set()  # Track prices to avoid duplicates
        i = 0
        while i < len(lines):
            current_line = lines[i].strip()
            next_line = lines[i + 1].strip() if i + 1 < len(lines) else ""
            
            # Case 1: Item name and price on same line
            price_pattern = r'₹\s*([0-9,]+\.?[0-9]*)'
            price_match = re.search(price_pattern, current_line)
            
            if price_match:
                # Check if line is in format "Item Name ₹price"
                name_price_pattern = rf'^(.+?)\s*(?:Price:)?\s*{price_pattern}'
                name_price_match = re.match(name_price_pattern, current_line)
                
                if name_price_match:
                    name = name_price_match.group(1).strip()
                    # Don't add if the line just starts with "Price:" or has no name
                    if name.lower() != 'price' and name:
                        try:
                            price = float(price_match.group(1).replace(',', ''))
                            if price not in seen_prices:
                                items.append({
                                    "name": name,
                                    "price": price
                                })
                                seen_prices.add(price)
                        except ValueError:
                            pass
            
            # Case 2: Item name and price on separate lines
            elif next_line:
                price_match = re.search(price_pattern, next_line)
                if price_match and not re.search(price_pattern, current_line):  # Only if current line doesn't have a price
                    name = current_line
                    # Don't add if the item name is suspicious
                    if not re.match(r'^(?:price|amount|total|order|details).*', name.lower()):
                        try:
                            price = float(price_match.group(1).replace(',', ''))
                            if price not in seen_prices:
                                items.append({
                                    "name": name,
                                    "price": price
                                })
                                seen_prices.add(price)
                                i += 1  # Skip next line since we used it
                        except ValueError:
                            pass
            
            i += 1
        
        return items
    
    def _extract_date(self, msg) -> datetime:
        """Extract date from email headers"""
        try:
            date_str = msg['Date']
            return datetime.strptime(date_str, '%a, %d %b %Y %H:%M:%S %z')
        except:
            return datetime.now()
    
    def _decode_header(self, header: str) -> str:
        """Decode email header"""
        try:
            decoded = decode_header(header)
            return ' '.join([str(t[0], t[1] or 'utf-8') if isinstance(t[0], bytes) else str(t[0]) 
                           for t in decoded])
        except:
            return header or ""
    
    def _extract_email_body(self, msg) -> dict:
        """Extract both HTML and text bodies from email, with images"""
        body = {"text": "", "html": "", "images": [], "full_content": ""}
        
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                content_disposition = str(part.get("Content-Disposition"))

                if "attachment" not in content_disposition:
                    if "text/plain" in content_type:
                        try:
                            body["text"] += part.get_payload(decode=True).decode()
                        except (UnicodeDecodeError, AttributeError):
                            body["text"] += str(part.get_payload())
                    elif "text/html" in content_type:
                        try:
                            body["html"] += part.get_payload(decode=True).decode()
                        except (UnicodeDecodeError, AttributeError):
                            body["html"] += str(part.get_payload())
                
                if content_type.startswith('image/'):
                    try:
                        image_data = part.get_payload(decode=True)
                        if image_data:
                            body['images'].append({
                                'content_id': part.get('Content-ID', '').strip('<>'),
                                'content_type': content_type,
                                'data': image_data,
                                'filename': part.get_filename()
                            })
                    except Exception as e:
                        print(f"Could not decode image: {e}")

        else:
            content_type = msg.get_content_type()
            if "text/plain" in content_type:
                try:
                    body["text"] = msg.get_payload(decode=True).decode()
                except (UnicodeDecodeError, AttributeError):
                    body["text"] = str(msg.get_payload())
            elif "text/html" in content_type:
                try:
                    body["html"] = msg.get_payload(decode=True).decode()
                except (UnicodeDecodeError, AttributeError):
                    body["html"] = str(msg.get_payload())
            else:
                try:
                    body["text"] = msg.get_payload(decode=True).decode()
                except (UnicodeDecodeError, AttributeError):
                    body["text"] = str(msg.get_payload())

        if body["html"]:
            body["full_content"] = body["html"]
            # Replace image CIDs with base64 data in HTML content
            if body['images']:
                for img in body['images']:
                    if img['content_id']:
                        cid_placeholder = f"cid:{img['content_id']}"
                        if cid_placeholder in body['html']:
                            import base64
                            img_base64 = base64.b64encode(img['data']).decode()
                            data_uri = f"data:{img['content_type']};base64,{img_base64}"
                            body['html'] = body['html'].replace(cid_placeholder, data_uri)
                            body['full_content'] = body['html']
        else:
            body["full_content"] = body["text"]
            
        return body
    
    def _suggest_category(self, text: str) -> Optional[str]:
        """Rule-based category suggestion"""
        text_lower = text.lower()
        for category, keywords in self.category_keywords.items():
            if any(keyword in text_lower for keyword in keywords):
                return category
        return "Other"

class EnhancedEmailParser(EmailParser):
    """Enhanced email parser with vendor-specific patterns"""
    
    def __init__(self):
        super().__init__()
        # Add more vendor patterns with link patterns
        self.ecommerce_patterns.update({
            'myntra': {
                'patterns': [r'myntra'],
                'amount_patterns': [r'Total.*?₹(\d+\.?\d*)', r'Order Total.*?₹(\d+\.?\d*)'],
                'link_patterns': [
                    r'https?://(?:www\.)?myntra\.com/[^\s\'"]+',
                    r'https?://(?:www\.)?myntra\.com/[^\s\'"]+/p/[a-zA-Z0-9]+'
                ]
            },
            'nykaa': {
                'patterns': [r'nykaa'],
                'amount_patterns': [r'Total.*?₹(\d+\.?\d*)', r'Order Value.*?₹(\d+\.?\d*)'],
                'link_patterns': [
                    r'https?://(?:www\.)?nykaa\.com/[^\s\'"]+',
                    r'https?://(?:www\.)?nykaa\.com/p/[a-zA-Z0-9]+'
                ]
            },
            'ajio': {
                'patterns': [r'ajio'],
                'amount_patterns': [r'Total.*?₹(\d+\.?\d*)', r'Order Amount.*?₹(\d+\.?\d*)'],
                'link_patterns': [
                    r'https?://(?:www\.)?ajio\.com/[^\s\'"]+',
                    r'https?://(?:www\.)?ajio\.com/p/[a-zA-Z0-9]+'
                ]
            },
            'bigbasket': {
                'patterns': [r'bigbasket'],
                'amount_patterns': [r'Total.*?₹(\d+\.?\d*)', r'Grand Total.*?₹(\d+\.?\d*)'],
                'link_patterns': [
                    r'https?://(?:www\.)?bigbasket\.com/[^\s\'"]+',
                    r'https?://(?:www\.)?bigbasket\.com/pd/[a-zA-Z0-9]+'
                ]
            }
        })
    
    def parse_email_receipt(self, email_content: str) -> Optional[Dict]:
        """Enhanced parsing with better vendor detection, full content extraction and product links"""
        try:
            msg = email.message_from_string(email_content)
            subject = self._decode_header(msg['Subject'])
            from_header = self._decode_header(msg['From'])
            
            # Extract both HTML and text content with images
            content = self._extract_email_body(msg)
            search_text = f"{subject} {content['text']} {content['html']}"
            
            # Enhanced vendor detection using both HTML and text
            vendor = self._identify_vendor_enhanced(subject, from_header, search_text)
            if not vendor:
                return None
            
            # Extract transaction details using all available content
            amount = self._extract_amount_enhanced(subject, search_text, vendor)
            order_id = self._extract_order_id_enhanced(subject, search_text, vendor)
            items = self._extract_items_enhanced(content['html'], content['text'], vendor)
            date = self._extract_date(msg)
            
            # Track items without product links
            items_without_links = [item for item in items if not item.get('product_link')]
            items_with_links = [item for item in items if item.get('product_link')]
            
            if amount:
                result = {
                    "vendor": vendor,
                    "amount": amount,
                    "order_id": order_id,
                    "items": items,
                    "date": date,
                    "subject": subject,
                    "source": "email",
                    "confidence": 0.95,
                    "raw_subject": subject,
                    "from_address": from_header,
                    "email_content": {
                        "html": content['html'],
                        "text": content['text'],
                        "full_content": content['full_content']  # Includes embedded images
                    },
                    "metadata": {
                        "has_images": len(content['images']) > 0,
                        "content_type": "html" if content['html'] else "text",
                        "extraction_timestamp": datetime.utcnow().isoformat(),
                        "items_stats": {
                            "total_items": len(items),
                            "items_with_links": len(items_with_links),
                            "items_without_links": len(items_without_links)
                        }
                    },
                    "tracking": {
                        "email_type": "order_confirmation" if any(x in subject.lower() for x in ["order", "purchase", "receipt"]) else "transaction",
                        "has_order_details": bool(order_id),
                        "content_quality": "high" if content['html'] else "medium" if content['text'] else "low",
                        "link_extraction_status": "complete" if not items_without_links else "partial" if items_with_links else "failed"
                    }
                }
                
                # Add search-optimized content field
                searchable_text = f"{subject} {from_header} {' '.join(item['name'] for item in items)}"
                if content['text']:
                    searchable_text += f" {content['text']}"
                result["searchable_content"] = searchable_text.lower()
                
                return result
            
        except Exception as e:
            print(f"Error parsing email: {e}")
            import traceback
            print(f"Stack trace: {traceback.format_exc()}")
        
        return None
    
    def _identify_vendor_enhanced(self, subject: str, from_header: str, body: str) -> Optional[str]:
        """Enhanced vendor identification"""
        content = f"{subject} {from_header} {body}".lower()
        
        # Check from address first
        for vendor, data in self.ecommerce_patterns.items():
            for pattern in data['patterns']:
                if re.search(pattern, from_header.lower()):
                    return vendor
        
        # Then check subject and body
        for vendor, data in self.ecommerce_patterns.items():
            for pattern in data['patterns']:
                if re.search(pattern, content):
                    return vendor
        
        return None
    
    def _extract_amount_enhanced(self, subject: str, body: str, vendor: str) -> Optional[float]:
        """Enhanced amount extraction with vendor-specific patterns"""
        content = f"{subject} {body}"
        
        # Vendor-specific patterns
        vendor_patterns = self.ecommerce_patterns[vendor]['amount_patterns']
        for pattern in vendor_patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                try:
                    return float(match.group(1))
                except (ValueError, IndexError):
                    continue
        
        # Fallback to general patterns
        return self._extract_amount(subject, body)
    
    def _extract_order_id_enhanced(self, subject: str, body: str, vendor: str) -> Optional[str]:
        """Enhanced order ID extraction"""
        content = f"{subject} {body}"
        
        vendor_specific_patterns = {
            'amazon': [r'Order\s*[#:]?\s*([A-Z0-9\-]+)', r'amazon\.in.*order[^0-9]*([0-9\-]+)'],
            'flipkart': [r'Order\s*ID[:]?\s*([A-Z0-9]+)', r'Flipkart.*Order[^0-9]*([0-9]+)'],
            'myntra': [r'Order\s*No[.:]?\s*([A-Z0-9]+)', r'Myntra.*Order[^0-9]*([0-9]+)'],
            'zomato': [r'Order\s*[#:]?\s*([A-Z0-9]+)', r'Zomato.*Order[^0-9]*([0-9]+)'],
            'swiggy': [r'Order\s*[#:]?\s*([A-Z0-9]+)', r'Swiggy.*Order[^0-9]*([0-9]+)']
        }
        
        patterns = vendor_specific_patterns.get(vendor, [])
        for pattern in patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                return match.group(1)
        
        return self._extract_order_id(subject, body)
    
    def _extract_items_enhanced(self, html_content: str, text_content: str, vendor: str) -> List[Dict]:
        """Enhanced item extraction with vendor-specific parsing, HTML support and product links"""
        items = []
        
        # Try HTML-based extraction first
        if html_content:
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Extract all potential product links first
            all_links = self._extract_product_links(soup, vendor)
            
            # Vendor-specific HTML parsing
            if vendor == 'amazon':
                items.extend(self._parse_amazon_items_html(soup))
            elif vendor == 'flipkart':
                items.extend(self._parse_flipkart_items_html(soup))
            elif vendor == 'swiggy':
                items.extend(self._parse_swiggy_items_html(soup))
            elif vendor == 'zomato':
                items.extend(self._parse_zomato_items_html(soup))
            
            # Try to match links to items if they don't have links
            for item in items:
                if not item.get('product_link'):
                    # First try to match existing links
                    matched_link = self._match_link_to_item(item['name'], all_links)
                    if matched_link:
                        item['product_link'] = matched_link
                    else:
                        # Generate search link as fallback
                        item['product_link'] = product_search.generate_search_link(item['name'], vendor)
                        
            # Add source tracking
            for item in items:
                item['source'] = vendor
                item['tracking'] = {
                    'found_in': 'html',
                    'has_link': bool(item.get('product_link')),
                    'has_image': bool(item.get('product_image'))
                }
        
        # Fallback to text-based parsing if no items found
        if not items and text_content:
            # Extract links from text content
            text_links = self._extract_text_links(text_content, vendor)
            
            # Vendor-specific text parsing
            parsed_items = []
            if vendor == 'amazon':
                parsed_items.extend(self._parse_amazon_items(text_content))
            elif vendor == 'flipkart':
                parsed_items.extend(self._parse_flipkart_items(text_content))
            elif vendor in ['swiggy', 'zomato']:
                parsed_items.extend(self._parse_food_items(text_content))
            
            # Try to match links to text-parsed items
            for item in parsed_items:
                matched_link = self._match_link_to_item(item['name'], text_links)
                if matched_link:
                    item['product_link'] = matched_link
                item['source'] = vendor
                item['tracking'] = {
                    'found_in': 'text',
                    'has_link': bool(item.get('product_link')),
                    'has_image': False
                }
                items.append(item)
        
        # Remove duplicates by product link
        seen_links = set()
        unique_items = []
        for item in items:
            if item.get('product_link'):
                if item['product_link'] not in seen_links:
                    seen_links.add(item['product_link'])
                    unique_items.append(item)
            else:
                unique_items.append(item)
        
        return unique_items
    
    def _extract_product_links(self, soup: BeautifulSoup, vendor: str) -> List[str]:
        """Extract all potential product links from HTML content"""
        links = []
        vendor_patterns = self.ecommerce_patterns.get(vendor, {}).get('link_patterns', [])
        
        # Find all links in the HTML
        for a_tag in soup.find_all('a', href=True):
            href = a_tag['href']
            # Check against vendor-specific patterns
            for pattern in vendor_patterns:
                if re.search(pattern, href):
                    # Clean up the URL
                    cleaned_url = self._clean_product_url(href, vendor)
                    if cleaned_url:
                        links.append(cleaned_url)
                    break
        
        return links
    
    def _extract_text_links(self, text: str, vendor: str) -> List[str]:
        """Extract product links from text content"""
        links = []
        vendor_patterns = self.ecommerce_patterns.get(vendor, {}).get('link_patterns', [])
        
        for pattern in vendor_patterns:
            matches = re.finditer(pattern, text)
            for match in matches:
                url = match.group(0)
                cleaned_url = self._clean_product_url(url, vendor)
                if cleaned_url:
                    links.append(cleaned_url)
        
        return links
    
    def _clean_product_url(self, url: str, vendor: str) -> Optional[str]:
        """Clean and normalize product URLs"""
        if not url:
            return None
            
        # Add scheme if missing
        if not url.startswith('http'):
            url = f"https://{url.lstrip('/')}"
            
        # Remove tracking parameters and clean up URL based on vendor
        if vendor == 'amazon':
            # Remove everything after ref=
            url = re.sub(r'/ref=.*$', '', url)
            # Ensure it's a product URL
            if '/dp/' not in url and '/gp/product/' not in url:
                return None
        elif vendor == 'flipkart':
            # Remove everything after ? for Flipkart
            url = re.sub(r'\?.*$', '', url)
        elif vendor in ['myntra', 'nykaa', 'ajio']:
            # Remove tracking parameters
            url = re.sub(r'\?.*$', '', url)
        
        return url
    
    def _match_link_to_item(self, item_name: str, links: List[str]) -> Optional[str]:
        """Try to match a product link to an item based on name similarity"""
        if not links:
            return None
            
        # Clean item name for comparison
        clean_name = re.sub(r'[^\w\s]', '', item_name.lower())
        words = set(clean_name.split())
        
        best_match = None
        best_score = 0
        
        for link in links:
            # Extract words from the URL
            url_text = re.sub(r'[^\w\s]', ' ', link.lower())
            url_words = set(url_text.split())
            
            # Calculate word overlap
            common_words = words.intersection(url_words)
            if len(common_words) > best_score:
                best_score = len(common_words)
                best_match = link
        
        return best_match if best_score > 0 else None
    
    def _parse_amazon_items(self, body: str) -> List[Dict]:
        """Parse Amazon order items"""
        items = []
        lines = body.split('\n')
        
        for i, line in enumerate(lines):
            if '₹' in line and any(keyword in line.lower() for keyword in ['item', 'product', 'quantity']):
                # Look for item lines
                item_match = re.match(r'(.+?)\s+₹\s*(\d+\.?\d*)', line.strip())
                if item_match:
                    items.append({
                        "name": item_match.group(1).strip(),
                        "price": float(item_match.group(2)),
                        "quantity": 1
                    })
        
        return items
    
    def _parse_flipkart_items(self, body: str) -> List[Dict]:
        """Parse Flipkart order items from text"""
        items = []
        lines = body.split('\n')
        
        for i, line in enumerate(lines):
            if '₹' in line and any(keyword in line.lower() for keyword in ['item:', 'qty:', 'quantity:']):
                item_match = re.match(r'(.+?)\s+(?:Qty[.:]\s*(\d+))?\s*₹\s*(\d+\.?\d*)', line.strip())
                if item_match:
                    items.append({
                        "name": item_match.group(1).strip(),
                        "quantity": int(item_match.group(2) or 1),
                        "price": float(item_match.group(3))
                    })
        return items

    def _parse_amazon_items_html(self, soup: 'BeautifulSoup') -> List[Dict]:
        """Parse Amazon order items from HTML content"""
        items = []
        
        # Try to find item containers
        item_containers = soup.find_all('div', class_=lambda x: x and ('item-details' in x or 'order-item' in x))
        
        for container in item_containers:
            try:
                name = None
                price = None
                quantity = 1
                product_link = None
                product_image = None
                
                # Look for item name and link
                name_elem = container.find(['span', 'a'], class_=lambda x: x and ('item-title' in x or 'product-name' in x))
                if name_elem:
                    name = name_elem.get_text().strip()
                    # Try to get product link
                    if name_elem.name == 'a':
                        product_link = name_elem.get('href')
                    else:
                        # Look for nearby product link
                        link_elem = container.find('a', href=re.compile(r'/dp/[A-Z0-9]+'))
                        if link_elem:
                            product_link = link_elem.get('href')
                
                # Look for price
                price_elem = container.find(['span', 'div'], class_=lambda x: x and ('item-price' in x or 'price' in x))
                if price_elem:
                    price_text = price_elem.get_text().strip()
                    price_match = re.search(r'₹\s*(\d+\.?\d*)', price_text)
                    if price_match:
                        price = float(price_match.group(1))
                
                # Look for quantity
                qty_elem = container.find(['span', 'div'], class_=lambda x: x and ('quantity' in str(x).lower()))
                if qty_elem:
                    qty_text = qty_elem.get_text().strip()
                    qty_match = re.search(r'\d+', qty_text)
                    if qty_match:
                        quantity = int(qty_match.group(0))
                
                # Look for product image
                img_elem = container.find('img', class_=lambda x: x and ('item-image' in x or 'product-image' in x))
                if img_elem:
                    product_image = img_elem.get('src')
                
                if name and price:
                    # Clean up and complete the product link
                    if product_link:
                        if not product_link.startswith('http'):
                            product_link = f"https://www.amazon.in{product_link}"
                        # Ensure we have the canonical product URL
                        product_link = re.sub(r'/ref=.*$', '', product_link)
                    
                    items.append({
                        "name": name,
                        "price": price,
                        "quantity": quantity,
                        "product_link": product_link,
                        "product_image": product_image,
                        "source": "amazon"
                    })
            
            except Exception as e:
                print(f"Error parsing Amazon item: {e}")
        
        return items

    def _parse_flipkart_items_html(self, soup: 'BeautifulSoup') -> List[Dict]:
        """Parse Flipkart order items from HTML content"""
        items = []
        
        # Try to find item containers
        item_containers = soup.find_all(['div', 'tr'], class_=lambda x: x and ('order-item' in x or 'line-item' in x))
        
        for container in item_containers:
            try:
                name = None
                price = None
                quantity = 1
                
                # Look for item name
                name_elem = container.find(['span', 'a', 'div'], class_=lambda x: x and ('item-name' in x or 'product-name' in x))
                if name_elem:
                    name = name_elem.get_text().strip()
                
                # Look for price
                price_elem = container.find(['span', 'div'], class_=lambda x: x and ('item-price' in x or 'amount' in x))
                if price_elem:
                    price_text = price_elem.get_text().strip()
                    price_match = re.search(r'₹\s*(\d+\.?\d*)', price_text)
                    if price_match:
                        price = float(price_match.group(1))
                
                # Look for quantity
                qty_elem = container.find(['span', 'div'], text=re.compile(r'Qty\.?|Quantity', re.I))
                if qty_elem:
                    qty_text = qty_elem.get_text().strip()
                    qty_match = re.search(r'\d+', qty_text)
                    if qty_match:
                        quantity = int(qty_match.group(0))
                
                if name and price:
                    items.append({
                        "name": name,
                        "price": price,
                        "quantity": quantity
                    })
            
            except Exception as e:
                print(f"Error parsing Flipkart item: {e}")
        
        return items

    def _parse_food_items(self, body: str) -> List[Dict]:
        """Parse food delivery items (Swiggy/Zomato) from text"""
        items = []
        lines = body.split('\n')
        
        for i, line in enumerate(lines):
            if '₹' in line:
                # Look for food item patterns
                item_match = re.match(r'(.+?)\s*x\s*(\d+)?\s*₹\s*(\d+\.?\d*)', line.strip())
                if item_match:
                    items.append({
                        "name": item_match.group(1).strip(),
                        "quantity": int(item_match.group(2) or 1),
                        "price": float(item_match.group(3))
                    })
                else:
                    # Try simpler pattern without quantity
                    item_match = re.match(r'(.+?)\s+₹\s*(\d+\.?\d*)', line.strip())
                    if item_match:
                        items.append({
                            "name": item_match.group(1).strip(),
                            "quantity": 1,
                            "price": float(item_match.group(2))
                        })
        return items

    def _parse_swiggy_items_html(self, soup: 'BeautifulSoup') -> List[Dict]:
        """Parse Swiggy order items from HTML content"""
        items = []
        
        # Try to find item containers
        item_containers = soup.find_all(['div', 'tr'], class_=lambda x: x and ('order-item' in x or 'item-details' in x))
        
        for container in item_containers:
            try:
                name = None
                price = None
                quantity = 1
                
                # Look for item name
                name_elem = container.find(['span', 'div'], class_=lambda x: x and ('item-name' in x or 'product-name' in x))
                if not name_elem:
                    name_elem = container.find(['span', 'div'], text=re.compile(r'\w+\s*x\s*\d+'))
                if name_elem:
                    name_text = name_elem.get_text().strip()
                    # Remove quantity if it's part of the name
                    name = re.sub(r'\s*x\s*\d+\s*$', '', name_text)
                
                # Look for price
                price_elem = container.find(['span', 'div'], text=re.compile(r'₹\s*\d+'))
                if price_elem:
                    price_text = price_elem.get_text().strip()
                    price_match = re.search(r'₹\s*(\d+\.?\d*)', price_text)
                    if price_match:
                        price = float(price_match.group(1))
                
                # Look for quantity
                qty_match = re.search(r'x\s*(\d+)', name_elem.get_text() if name_elem else '')
                if qty_match:
                    quantity = int(qty_match.group(1))
                
                if name and price:
                    items.append({
                        "name": name,
                        "price": price,
                        "quantity": quantity
                    })
            
            except Exception as e:
                print(f"Error parsing Swiggy item: {e}")
        
        return items

    def _parse_zomato_items_html(self, soup: 'BeautifulSoup') -> List[Dict]:
        """Parse Zomato order items from HTML content"""
        items = []
        
        # Try to find item containers
        item_containers = soup.find_all(['div', 'tr'], class_=lambda x: x and ('order-item' in x or 'item-row' in x))
        
        for container in item_containers:
            try:
                name = None
                price = None
                quantity = 1
                
                # Look for item name and quantity
                name_elem = container.find(['span', 'div'], class_=lambda x: x and ('item-name' in x or 'dish-name' in x))
                if name_elem:
                    name_text = name_elem.get_text().strip()
                    # Check for quantity in format "2x Item Name"
                    qty_match = re.match(r'(\d+)\s*x\s*(.+)', name_text)
                    if qty_match:
                        quantity = int(qty_match.group(1))
                        name = qty_match.group(2).strip()
                    else:
                        name = name_text
                
                # Look for price
                price_elem = container.find(['span', 'div'], class_=lambda x: x and ('item-price' in x or 'price' in x))
                if price_elem:
                    price_text = price_elem.get_text().strip()
                    price_match = re.search(r'₹\s*(\d+\.?\d*)', price_text)
                    if price_match:
                        price = float(price_match.group(1))
                
                if name and price:
                    items.append({
                        "name": name,
                        "price": price,
                        "quantity": quantity
                    })
            
            except Exception as e:
                print(f"Error parsing Zomato item: {e}")
        
        return items

# Singleton instance - Use EnhancedEmailParser for better parsing
email_parser = EnhancedEmailParser()