
from pydantic import BaseModel
from typing import Optional, Dict
from datetime import datetime
from typing import Optional
# ECommerceOrder Schemas
class ECommerceOrderBase(BaseModel):
    order_id: str
    vendor: str
    platform: str = "Amazon"
    order_date: Optional[datetime] = None
    total_amount: Optional[float] = None
    status: Optional[str] = None
    raw_data: Optional[str] = None

class ECommerceOrderCreate(ECommerceOrderBase):
    pass

class ECommerceOrderOut(ECommerceOrderBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional, List

# Product Schemas
class ProductBase(BaseModel):
    name: str
    description: Optional[str] = None
    email_extract: Optional[str] = None
    product_link: Optional[str] = None
    price: Optional[float] = None
    vendor: Optional[str] = None
    order_id: Optional[str] = None
    platform: Optional[str] = "Amazon"

class ProductCreate(ProductBase):
    pass

class ProductOut(ProductBase):
    id: int
    is_deleted: int = 0
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ProductLifecycleBase(BaseModel):
    purchase_date: Optional[datetime] = None
    warranty_expires_at: Optional[datetime] = None
    return_window_end: Optional[datetime] = None
    replacement_contact: Optional[str] = None
    reminders_enabled: bool = True


class ProductLifecycleCreate(ProductLifecycleBase):
    pass


class ProductLifecycleUpdate(ProductLifecycleBase):
    pass


class ProductLifecycleOut(ProductLifecycleBase):
    id: int
    product_id: int
    last_notified_at: Optional[datetime] = None
    next_notification_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ProductInvoiceBase(BaseModel):
    invoice_number: Optional[str] = None
    invoice_url: Optional[str] = None
    invoice_total: Optional[float] = None
    invoice_date: Optional[datetime] = None
    source: Optional[str] = "manual"
    notes: Optional[str] = None


class ProductInvoiceCreate(ProductInvoiceBase):
    pass


class ProductInvoiceOut(ProductInvoiceBase):
    id: int
    product_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ProductCareSummary(BaseModel):
    upcoming: List[ProductLifecycleOut]
    recent_invoices: List[ProductInvoiceOut]

# User Schemas
class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None

class UserCreate(UserBase):
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(UserBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None

# Transaction Schemas
class TransactionBase(BaseModel):
    amount: float
    description: Optional[str] = None
    category: Optional[str] = None
    date: Optional[datetime] = None

class TransactionCreate(TransactionBase):
    pass

class TransactionOut(TransactionBase):
    id: int
    user_id: int
    created_at: datetime

    class Config:
        from_attributes = True

# Product Suggestion Schema
class ProductSuggestionOut(BaseModel):
    name: str
    price: float
    review_score: float
    url: str

# Response schemas for authentication
class RegisterResponse(BaseModel):
    message: str
    user: UserOut

class LoginResponse(BaseModel):
    message: str
    user_id: int
    email: str


class IoTDeviceBase(BaseModel):
    name: str
    device_type: Optional[str] = "sensor"
    location: Optional[str] = None
    status: Optional[str] = "online"
    last_reading_value: Optional[float] = None
    last_reading_unit: Optional[str] = None
    threshold_min: Optional[float] = None
    threshold_max: Optional[float] = None
    user_id: Optional[int] = None


class IoTDeviceCreate(IoTDeviceBase):
    pass


class IoTDeviceOut(IoTDeviceBase):
    id: int
    last_reported_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class IoTReadingIn(BaseModel):
    value: float
    unit: Optional[str] = None
    recorded_at: Optional[datetime] = None


class IoTAlertBase(BaseModel):
    device_id: int
    title: str
    message: str
    severity: Optional[str] = "info"


class IoTAlertCreate(IoTAlertBase):
    pass


class IoTAlertOut(BaseModel):
    id: int
    device_id: int
    title: str
    message: str
    severity: str
    status: str
    created_at: datetime
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    pushes_sent: Optional[int] = None

    class Config:
        from_attributes = True


class DashboardNotification(BaseModel):
    id: str
    title: str
    body: str
    category: str
    severity: str = "info"
    action_label: Optional[str] = None
    action_payload: Optional[Dict] = None
    created_at: datetime