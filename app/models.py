# app/models.py
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text, UniqueConstraint, Boolean
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base  # Import Base from database

# ECommerceOrder model for storing raw e-commerce orders
class ECommerceOrder(Base):
    __tablename__ = "ecommerce_orders"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(String(100), index=True, nullable=False)
    vendor = Column(String(100), nullable=False)
    platform = Column(String(50), nullable=False, default="Amazon")
    order_date = Column(DateTime, nullable=True)
    total_amount = Column(Float, nullable=True)
    status = Column(String(50), nullable=True)
    raw_data = Column(Text, nullable=True)  # Store raw JSON or HTML for future parsing
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    transactions = relationship("Transaction", back_populates="owner")

class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    amount = Column(Float, nullable=False)
    description = Column(String(500))
    category = Column(String(100), index=True)
    date = Column(DateTime, default=datetime.utcnow)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    owner = relationship("User", back_populates="transactions")


# Product model for product catalog
class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), index=True, nullable=False)  # Removed unique constraint
    description = Column(Text)
    email_extract = Column(Text, nullable=True)
    product_link = Column(String(512), nullable=True)
    vendor = Column(String(100), nullable=True)
    platform = Column(String(50), nullable=False, default="Amazon")  # New column for source platform
    order_id = Column(String(100), nullable=True)  # To track which order this came from
    is_deleted = Column(Integer, default=0)  # Soft delete flag
    price = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    lifecycle = relationship("ProductLifecycle", back_populates="product", uselist=False, cascade="all, delete-orphan", single_parent=True)
    invoices = relationship("ProductInvoice", back_populates="product", cascade="all, delete-orphan")

    __table_args__ = (
        # Make combination of name, vendor, and order_id unique instead of just name
        # This allows same product to exist from different vendors/orders
        UniqueConstraint('name', 'vendor', 'order_id', name='uix_product_vendor_order'),
    )


class ProductLifecycle(Base):
    __tablename__ = "product_lifecycles"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, unique=True)
    purchase_date = Column(DateTime, nullable=True)
    warranty_expires_at = Column(DateTime, nullable=True)
    return_window_end = Column(DateTime, nullable=True)
    replacement_contact = Column(String(255), nullable=True)
    reminders_enabled = Column(Boolean, default=True)
    last_notified_at = Column(DateTime, nullable=True)
    next_notification_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    product = relationship("Product", back_populates="lifecycle")


class ProductInvoice(Base):
    __tablename__ = "product_invoices"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    invoice_number = Column(String(100), nullable=True)
    invoice_url = Column(String(512), nullable=True)
    invoice_total = Column(Float, nullable=True)
    invoice_date = Column(DateTime, nullable=True)
    source = Column(String(50), default="manual")
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    product = relationship("Product", back_populates="invoices")


class IoTDevice(Base):
    __tablename__ = "iot_devices"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    device_type = Column(String(50), nullable=False, default="sensor")
    location = Column(String(100), nullable=True)
    status = Column(String(30), default="online")
    last_reading_value = Column(Float, nullable=True)
    last_reading_unit = Column(String(16), nullable=True)
    last_reported_at = Column(DateTime, nullable=True)
    threshold_min = Column(Float, nullable=True)
    threshold_max = Column(Float, nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    alerts = relationship("IoTAlert", back_populates="device", cascade="all, delete-orphan")


class IoTAlert(Base):
    __tablename__ = "iot_alerts"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("iot_devices.id"), nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(String(20), default="info")
    status = Column(String(20), default="open")
    created_at = Column(DateTime, default=datetime.utcnow)
    acknowledged_at = Column(DateTime, nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    pushes_sent = Column(Integer, default=0)

    device = relationship("IoTDevice", back_populates="alerts")

# Store raw user events to build interest profiles over time (persistent)
class UserEvent(Base):
    __tablename__ = "user_events"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True, nullable=False)
    event_type = Column(String(50), nullable=False)  # search_query, offer_click, google_search, site_visit, site_search, purchase
    source = Column(String(20), nullable=False, default="in-app")  # in-app, chrome, ext, gmail
    url = Column(String(1024), nullable=True)
    domain = Column(String(255), nullable=True)
    query = Column(String(512), nullable=True)
    payload = Column(Text, nullable=True)  # JSON string with extra fields
    ts = Column(DateTime, default=datetime.utcnow, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)


# Track ingestion progress for external sources (e.g., Chrome history) so we only process new rows
class EventIngestionCursor(Base):
    __tablename__ = "event_ingestion_cursors"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True, nullable=False)
    source = Column(String(100), nullable=False)  # e.g., "chrome:Default"
    cursor = Column(String(100), nullable=True)   # last processed position (e.g., Chrome last_visit_time)
    profile_name = Column(String(100), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# Optionally persist computed interest profile snapshot for faster reads
class InterestProfile(Base):
    __tablename__ = "interest_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True, nullable=False)
    profile_json = Column(Text, nullable=False)  # JSON blob of categories/brands/vendors/price_bands with scores
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# User-level settings and preferences (e.g., scheduled scans)
class UserSettings(Base):
    __tablename__ = "user_settings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True, nullable=False, unique=True)
    chrome_daily_scan_enabled = Column(Integer, default=0)  # 0/1 for false/true
    chrome_profile = Column(String(100), default="Default")
    chrome_scan_limit = Column(Integer, default=5000)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)