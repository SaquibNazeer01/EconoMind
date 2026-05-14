# app/main.py
from .routes import enhanced
from .routes import dashboard
from .routes import integration
from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import text
from .database import engine, Base
from . import models
from .database import get_db
from .routes import auth, transactions  # Import transaction routes
from datetime import datetime
import time
from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import text
from .database import engine, Base
from . import models
from .database import get_db
from .routes import auth, transactions, dashboard, integration, products, iot
from datetime import datetime
import time
from fastapi.middleware.cors import CORSMiddleware
from .routes import google_auth
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import timedelta
from .database import SessionLocal
from .services.history_miner import scan_chrome_history
from .services.interest_detector import interest_detector
import json

# Create tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="EconoMind API",
    version="0.1.0",
    description="AI-Powered Expense Tracking with XAI"
)

# Include routes
app.include_router(auth.router)
app.include_router(transactions.router)  # Add transaction routes
app.include_router(integration.router)
app.include_router(dashboard.router)
app.include_router(enhanced.router)
app.include_router(google_auth.router)

from .routes import suggestions
app.include_router(products.router)
app.include_router(suggestions.router)
app.include_router(iot.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # React dev server
    allow_credentials=True,
    allow_methods=["*"],  # Allow all methods
    allow_headers=["*"],  # Allow all headers
)

# Optional: include Voice Search router when feature flag is enabled.
try:
    from .voice_search.config import voice_feature_enabled
    if voice_feature_enabled():
        try:
            from .voice_search.router import router as voice_router
            app.include_router(voice_router)
            print("[voice] Voice Search routes enabled at /voice")
        except RuntimeError as e:
            # Likely missing python-multipart; skip gracefully.
            print(f"[voice] Skipping voice routes: {e}")
        except Exception as e:
            print(f"[voice] Failed to include voice routes: {e}")
except Exception:
    # Voice module not available or feature disabled
    pass

# Middleware for logging
@app.middleware("http")
async def add_process_time_header(request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response

@app.get("/")
def root():
    return {
        "message": "Welcome to EconoMind API",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health"
    }

@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "database": "connected",
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database connection failed: {e}"
        )

@app.get("/api/info")
def api_info():
    return {
        "name": "EconoMind",
        "description": "AI-Powered Expense Tracking with Explainable AI",
        "features": [
            "Expense tracking",
            "AI categorization",
            "XAI explanations",
            "Savings recommendations"
        ],
        "version": "0.1.0"
    }

# ---------------- Scheduling: Daily Chrome History Scans ---------------- #
scheduler = BackgroundScheduler(timezone="UTC")

def run_chrome_scans_job():
    """Run incremental Chrome scans for all users who opted in."""
    db = SessionLocal()
    try:
        enabled = db.query(models.UserSettings).filter_by(chrome_daily_scan_enabled=1).all()
        for s in enabled:
            try:
                added = scan_chrome_history(db, user_id=s.user_id, profile_name=s.chrome_profile or "Default", max_rows=s.chrome_scan_limit or 5000)
                print(f"[scheduler] Scanned user={s.user_id} profile={s.chrome_profile} added={added}")
                # After ingestion, compute and persist a snapshot of interests for fast reads
                txns = db.query(models.Transaction).filter_by(user_id=s.user_id).order_by(models.Transaction.date.desc()).limit(500).all()
                events = db.query(models.UserEvent).filter_by(user_id=s.user_id).order_by(models.UserEvent.ts.desc()).limit(5000).all()
                interests_tx = interest_detector.detect_interests(txns)
                interests_ev = interest_detector.detect_interests_from_events(events)
                merged = interest_detector.merge_interests(interests_tx, interests_ev)
                # Upsert InterestProfile
                prof = db.query(models.InterestProfile).filter_by(user_id=s.user_id).first()
                blob = json.dumps(merged)
                if prof is None:
                    prof = models.InterestProfile(user_id=s.user_id, profile_json=blob)
                    db.add(prof)
                else:
                    prof.profile_json = blob
            except Exception as e:
                print(f"[scheduler] Scan failed for user={s.user_id}: {e}")
        # Commit if any cursors/events were added during scans
        db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass
        print(f"[scheduler] Error during scan job: {e}")
    finally:
        db.close()

@app.on_event("startup")
def start_scheduler():
    try:
        # Run once at startup (delayed) and then every 24 hours
        scheduler.add_job(run_chrome_scans_job, 'interval', hours=24, id='daily_chrome_scans', replace_existing=True)
        scheduler.start()
        print("[scheduler] BackgroundScheduler started")
    except Exception as e:
        print(f"[scheduler] Failed to start: {e}")

@app.on_event("shutdown")
def shutdown_scheduler():
    try:
        scheduler.shutdown(wait=False)
        print("[scheduler] BackgroundScheduler stopped")
    except Exception:
        pass

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)