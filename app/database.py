# app/database.py
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
import os
try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None

# Load environment variables from .env file (if python-dotenv is installed)
if load_dotenv:
    try:
        load_dotenv()
    except Exception:
        pass

# Prefer DATABASE_URL from environment; fallback to local SQLite for dev
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL or not DATABASE_URL.strip():
    DATABASE_URL = "sqlite:///./economind.db"

print(f"[database] Using database URL: {DATABASE_URL}")

# Create engine (add sqlite connect args when needed)
engine_kwargs = {}
if DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}
engine = create_engine(DATABASE_URL, **engine_kwargs)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create base class for models
Base = declarative_base()

# Dependency to get database session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()