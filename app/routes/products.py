from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta
from sqlalchemy import or_, and_
from ..database import get_db
from .. import models, schemas
from sqlalchemy.exc import SQLAlchemyError
import re

router = APIRouter(prefix="/products", tags=["Products"])


def _get_active_product(product_id: int, db: Session) -> models.Product:
    product = db.query(models.Product).filter(
        models.Product.id == product_id,
        models.Product.is_deleted == 0
    ).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


def _next_notification_ts(lifecycle: models.ProductLifecycle) -> Optional[datetime]:
    """Return the next reminder timestamp based on earliest upcoming milestone."""
    upcoming = [dt for dt in [lifecycle.warranty_expires_at, lifecycle.return_window_end] if dt]
    if not upcoming:
        return None
    soonest = min(upcoming)
    reminder_day = soonest - timedelta(days=7)
    now = datetime.utcnow()
    return reminder_day if reminder_day > now else now

@router.post("/", response_model=schemas.ProductOut)
def create_product(product: schemas.ProductCreate, db: Session = Depends(get_db)):
    # Check for existing non-deleted product with same name, vendor, and order_id
    db_product = db.query(models.Product).filter(
        models.Product.name == product.name,
        models.Product.vendor == product.vendor,
        models.Product.order_id == product.order_id,
        models.Product.is_deleted == 0
    ).first()
    
    if db_product:
        raise HTTPException(status_code=400, detail="Product already exists and is active")

    # Sanitize/limit description to avoid DB column size errors
    max_desc_len = 500
    desc = (product.description or '')
    # Strip HTML tags (email previews often contain HTML) and collapse whitespace
    try:
        desc = re.sub(r'<[^>]+>', ' ', desc)
    except Exception:
        pass
    desc = ' '.join(desc.split())
    if len(desc) > max_desc_len:
        desc = desc[:max_desc_len]

    new_product = models.Product(
        name=product.name,
        description=desc,
        email_extract=product.email_extract,
        product_link=product.product_link,
        price=product.price,
        vendor=product.vendor,
        order_id=product.order_id,
        is_deleted=0
    )
    try:
        db.add(new_product)
        db.commit()
        db.refresh(new_product)
        # If product_link wasn't provided, try to extract first HTTP(S) link from email_extract
        if not new_product.product_link and new_product.email_extract:
            try:
                links = re.findall(r'https?://[^\s"\'>]+', new_product.email_extract)
                if links:
                    new_product.product_link = links[0]
                    db.add(new_product)
                    db.commit()
                    db.refresh(new_product)
            except Exception:
                pass

        return new_product
    except SQLAlchemyError as e:
        db.rollback()
        # Log error server-side and surface a friendly message
        # In production, consider using structured logging instead of print
        print('Error creating product:', e)
        raise HTTPException(status_code=500, detail='Failed to create product due to database error')

@router.get("/", response_model=List[schemas.ProductOut])
def get_products(skip_deleted: bool = True, db: Session = Depends(get_db)):
    """
    Get all products. By default, skips deleted products.
    """
    query = db.query(models.Product)
    if skip_deleted:
        query = query.filter(models.Product.is_deleted == 0)
    return query.order_by(models.Product.created_at.desc()).all()

@router.delete("/{product_id}")
def delete_product(product_id: int, db: Session = Depends(get_db)):
    """
    Soft delete a product by ID.
    """
    product = db.query(models.Product).filter(
        models.Product.id == product_id,
        models.Product.is_deleted == 0
    ).first()
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found"
        )
    
    # Soft delete
    product.is_deleted = 1
    db.commit()
    
    return {"message": "Product soft deleted successfully"}

@router.put("/{product_id}/restore")
def restore_product(product_id: int, db: Session = Depends(get_db)):
    """
    Restore a soft-deleted product
    """
    product = db.query(models.Product).filter(
        models.Product.id == product_id,
        models.Product.is_deleted == 1
    ).first()
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Deleted product not found"
        )
    
    product.is_deleted = 0
    db.commit()
    
    return {"message": "Product restored successfully"}

def _upcoming_lifecycle_records(db: Session, days: int, include_overdue: bool) -> List[models.ProductLifecycle]:
    now = datetime.utcnow()
    window_end = now + timedelta(days=max(1, days))
    query = db.query(models.ProductLifecycle).join(models.Product).filter(models.Product.is_deleted == 0)
    upcoming_filters = or_(
        and_(
            models.ProductLifecycle.warranty_expires_at.isnot(None),
            models.ProductLifecycle.warranty_expires_at <= window_end
        ),
        and_(
            models.ProductLifecycle.return_window_end.isnot(None),
            models.ProductLifecycle.return_window_end <= window_end
        )
    )
    query = query.filter(upcoming_filters)
    if not include_overdue:
        query = query.filter(
            or_(
                and_(
                    models.ProductLifecycle.warranty_expires_at.isnot(None),
                    models.ProductLifecycle.warranty_expires_at >= now
                ),
                and_(
                    models.ProductLifecycle.return_window_end.isnot(None),
                    models.ProductLifecycle.return_window_end >= now
                )
            )
        )

    lifecycles = query.all()

    def _sort_key(lc: models.ProductLifecycle):
        candidates = [d for d in (lc.warranty_expires_at, lc.return_window_end) if d]
        return min(candidates) if candidates else datetime.max

    lifecycles.sort(key=_sort_key)
    return lifecycles


@router.post("/{product_id}/lifecycle", response_model=schemas.ProductLifecycleOut)
def upsert_product_lifecycle(
    product_id: int,
    payload: schemas.ProductLifecycleCreate,
    db: Session = Depends(get_db)
):
    product = _get_active_product(product_id, db)
    lifecycle = product.lifecycle or models.ProductLifecycle(product_id=product.id)
    for field, value in payload.dict(exclude_unset=True).items():
        setattr(lifecycle, field, value)
    lifecycle.next_notification_at = _next_notification_ts(lifecycle) if lifecycle.reminders_enabled else None
    db.add(lifecycle)
    db.commit()
    db.refresh(lifecycle)
    return lifecycle


@router.get("/lifecycle/upcoming", response_model=List[schemas.ProductLifecycleOut])
def get_upcoming_lifecycle_items(
    days: int = 45,
    include_overdue: bool = True,
    db: Session = Depends(get_db)
):
    return _upcoming_lifecycle_records(db, days, include_overdue)


@router.post("/{product_id}/invoices", response_model=schemas.ProductInvoiceOut)
def add_invoice(
    product_id: int,
    payload: schemas.ProductInvoiceCreate,
    db: Session = Depends(get_db)
):
    product = _get_active_product(product_id, db)
    invoice_data = payload.dict(exclude_unset=True)
    invoice = models.ProductInvoice(product_id=product.id, **invoice_data)
    if not invoice.invoice_date:
        invoice.invoice_date = datetime.utcnow()
    db.add(invoice)
    db.commit()
    db.refresh(invoice)
    return invoice


@router.get("/{product_id}/invoices", response_model=List[schemas.ProductInvoiceOut])
def list_invoices(product_id: int, db: Session = Depends(get_db)):
    product = _get_active_product(product_id, db)
    invoices = db.query(models.ProductInvoice).filter_by(product_id=product.id).all()
    invoices.sort(
        key=lambda inv: (inv.invoice_date or inv.created_at or datetime.min),
        reverse=True
    )
    return invoices


@router.delete("/invoices/{invoice_id}")
def delete_invoice(invoice_id: int, db: Session = Depends(get_db)):
    invoice = db.query(models.ProductInvoice).filter(models.ProductInvoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    db.delete(invoice)
    db.commit()
    return {"message": "Invoice removed"}


@router.get("/care/summary", response_model=schemas.ProductCareSummary)
def product_care_summary(
    days: int = 45,
    db: Session = Depends(get_db)
):
    upcoming = _upcoming_lifecycle_records(db, days, include_overdue=True)
    recent_invoices = db.query(models.ProductInvoice).order_by(models.ProductInvoice.created_at.desc()).limit(25).all()
    return {
        "upcoming": upcoming,
        "recent_invoices": recent_invoices
    }
