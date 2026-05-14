# config.py
import os
from dotenv import load_dotenv

load_dotenv()
# Also load frontend env if present (for local dev keys like REACT_APP_SERP_API_KEY)
try:
    fe_env = os.path.join(os.path.dirname(__file__), 'frontend', '.env.local')
    if os.path.exists(fe_env):
        load_dotenv(fe_env, override=False)
except Exception:
    pass

class Config:
    # Database
    DATABASE_URL = os.getenv("DATABASE_URL")
    
    # Email Services
    EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "gmail")
    
    # SMS Services (Twilio)
    TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
    TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
    TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")
    
    # Affiliate APIs
    AMAZON_AFFILIATE_KEY = os.getenv("AMAZON_AFFILIATE_KEY")
    FLIPKART_AFFILIATE_KEY = os.getenv("FLIPKART_AFFILIATE_KEY")
    # Search/Shopping APIs
    SERP_API_KEY = os.getenv("SERP_API_KEY") or os.getenv("REACT_APP_SERP_API_KEY")
    
    # Security
    SECRET_KEY = os.getenv("SECRET_KEY")
    ALGORITHM = os.getenv("ALGORITHM", "HS256")
    
    # Environment
    ENVIRONMENT = os.getenv("ENVIRONMENT", "development")

config = Config()