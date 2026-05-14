# app/routes/google_auth.py
from fastapi import APIRouter, HTTPException, Request, Depends
from fastapi.responses import RedirectResponse, JSONResponse
from typing import Dict
import json
from google.oauth2.credentials import Credentials
from ..services.gmail_service import gmail_service
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import UserEvent

router = APIRouter(prefix="/auth", tags=["Authentication"])

# Store temporary credentials
temp_credentials = {}

@router.get("/google")
async def google_auth():
    """Initiate Google OAuth2 flow"""
    try:
        auth_url = gmail_service.get_authorization_url()
        if not auth_url:
            raise HTTPException(status_code=500, detail="Failed to create authorization URL")
        
        return RedirectResponse(auth_url)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Authentication initialization failed: {str(e)}")

@router.get("/google/callback")
async def google_auth_callback(code: str, request: Request):
    """Handle Google OAuth2 callback"""
    try:
        if not code:
            raise HTTPException(status_code=400, detail="Authorization code missing")
        
        credentials = gmail_service.exchange_code_for_token(code)
        if not credentials:
            raise HTTPException(status_code=400, detail="Failed to exchange code for token")
        
        # Store credentials
        user_id = "demo_user"
        temp_credentials[user_id] = credentials.to_json()
        
        # Test connection by fetching orders
        orders = gmail_service.fetch_order_emails(credentials, max_results=5)
        
        return JSONResponse({
            "success": True,
            "message": "Gmail connected successfully",
            "orders_found": len(orders),
            "orders": orders,
            "debug_info": {
                "query_used": "Indian e-commerce vendors",
                "parsing_method": "enhanced_regex"
            }
        })
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Authentication failed: {str(e)}")

@router.post("/google/fetch-orders")
async def fetch_gmail_orders(auth_data: Dict):
    """Fetch orders from Gmail using stored credentials"""
    try:
        user_id = auth_data.get("user_id", "demo_user")
        credentials_json = temp_credentials.get(user_id)
        
        if not credentials_json:
            raise HTTPException(status_code=401, detail="Not authenticated with Gmail")
        
        credentials = Credentials.from_authorized_user_info(json.loads(credentials_json))
        orders = gmail_service.fetch_order_emails(credentials, max_results=25)
        
        return {
            "success": True,
            "orders": orders,
            "count": len(orders),
            "has_orders": len(orders) > 0
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching orders: {str(e)}")

@router.post("/google/fetch-orders-custom")
async def fetch_gmail_orders_custom(request: Dict):
    """Fetch orders from Gmail with custom limit"""
    try:
        user_id = request.get("user_id", "demo_user")
        max_results = request.get("max_results", 100)
        
        credentials_json = temp_credentials.get(user_id)
        
        if not credentials_json:
            raise HTTPException(status_code=401, detail="Not authenticated with Gmail")
        
        credentials = Credentials.from_authorized_user_info(json.loads(credentials_json))
        orders = gmail_service.fetch_order_emails(credentials, max_results=max_results)
        
        return {
            "success": True,
            "orders": orders,
            "count": len(orders),
            "max_results": max_results,
            "has_orders": len(orders) > 0
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching orders: {str(e)}")

@router.get("/google/status")
async def get_gmail_status():
    """Get Gmail connection status"""
    user_id = "demo_user"
    credentials_json = temp_credentials.get(user_id)
    
    return {
        "connected": credentials_json is not None,
        "has_credentials": bool(credentials_json),
        "user_id": user_id
    }

@router.get("/google/disconnect")
async def disconnect_gmail():
    """Disconnect Gmail integration"""
    user_id = "demo_user"
    if user_id in temp_credentials:
        del temp_credentials[user_id]
    
    return {"success": True, "message": "Gmail disconnected"}

@router.post("/debug/test-parser")
async def test_email_parser(sample_content: Dict):
    """Test the email parser with sample content"""
    try:
        content = sample_content.get("content", "")
        if not content:
            raise HTTPException(status_code=400, detail="Sample content required")
        
        # Use the parsing logic directly
        result = gmail_service._parse_email_content(
            sample_content.get("subject", ""),
            sample_content.get("from", ""),
            content
        )
        
        return {
            "parsed_successfully": result is not None,
            "result": result,
            "input_sample": content[:200] + "..." if len(content) > 200 else content
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Test failed: {str(e)}")

@router.post("/google/ingest-orders-to-events")
async def ingest_gmail_orders_to_events(payload: Dict, db: Session = Depends(get_db)):
    """Fetch order emails and persist them as UserEvent 'purchase' entries for a user."""
    try:
        user_id = payload.get("user_id")
        max_results = int(payload.get("max_results", 50))
        if not isinstance(user_id, int):
            raise HTTPException(status_code=400, detail="user_id (int) is required")
        credentials_json = temp_credentials.get(str(user_id), temp_credentials.get("demo_user"))
        if not credentials_json:
            raise HTTPException(status_code=401, detail="Not authenticated with Gmail")
        credentials = Credentials.from_authorized_user_info(json.loads(credentials_json))
        orders = gmail_service.fetch_order_emails(credentials, max_results=max_results)
        added = 0
        for od in orders:
            items = od.get("items") or []
            base_payload = {
                "vendor": od.get("vendor"),
                "order_id": od.get("order_id"),
                "amount": od.get("amount"),
                "product_links": od.get("product_links"),
                "source": "gmail"
            }
            if items:
                for it in items:
                    try:
                        ev = UserEvent(
                            user_id=user_id,
                            event_type="purchase",
                            source="gmail",
                            url=(it.get("product_link") if isinstance(it, dict) else None),
                            domain=od.get("vendor"),
                            query=(it.get("name") if isinstance(it, dict) else None),
                            payload=json.dumps({**base_payload, "item": it}),
                        )
                        db.add(ev)
                        added += 1
                    except Exception:
                        continue
            else:
                ev = UserEvent(
                    user_id=user_id,
                    event_type="purchase",
                    source="gmail",
                    domain=od.get("vendor"),
                    query=od.get("subject"),
                    payload=json.dumps(base_payload),
                )
                db.add(ev)
                added += 1
        if added:
            db.commit()
        return {"status": "ok", "orders_found": len(orders), "events_added": added}
    except HTTPException:
        raise
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail=f"Failed to ingest orders: {str(e)}")

@router.post("/google/ingest-offers-to-events")
async def ingest_gmail_offers_to_events(payload: Dict, db: Session = Depends(get_db)):
    """Fetch promotional emails and persist them as UserEvent 'email_offer' entries."""
    try:
        user_id = payload.get("user_id")
        max_results = int(payload.get("max_results", 50))
        if not isinstance(user_id, int):
            raise HTTPException(status_code=400, detail="user_id (int) is required")
        credentials_json = temp_credentials.get(str(user_id), temp_credentials.get("demo_user"))
        if not credentials_json:
            raise HTTPException(status_code=401, detail="Not authenticated with Gmail")
        credentials = Credentials.from_authorized_user_info(json.loads(credentials_json))
        offers = gmail_service.fetch_offer_emails(credentials, max_results=max_results)
        added = 0
        for of in offers:
            try:
                ev = UserEvent(
                    user_id=user_id,
                    event_type="email_offer",
                    source="gmail",
                    domain=of.get("vendor"),
                    query=(of.get("subject") or None),
                    payload=json.dumps(of),
                )
                db.add(ev)
                added += 1
            except Exception:
                continue
        if added:
            db.commit()
        return {"status": "ok", "offers_found": len(offers), "events_added": added}
    except HTTPException:
        raise
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail=f"Failed to ingest offers: {str(e)}")