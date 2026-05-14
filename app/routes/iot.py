from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/iot", tags=["IoT"])


def _device_or_404(device_id: int, db: Session) -> models.IoTDevice:
    device = db.query(models.IoTDevice).filter(models.IoTDevice.id == device_id).first()
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    return device


def _alert_or_404(alert_id: int, db: Session) -> models.IoTAlert:
    alert = db.query(models.IoTAlert).filter(models.IoTAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    return alert


def _create_alert(
    db: Session,
    device: models.IoTDevice,
    title: str,
    message: str,
    severity: str,
    status_value: str = "open"
) -> models.IoTAlert:
    alert = models.IoTAlert(
        device_id=device.id,
        title=title,
        message=message,
        severity=severity,
        status=status_value,
        created_at=datetime.utcnow()
    )
    db.add(alert)
    db.flush()
    device.status = "alert" if status_value == "open" else device.status
    return alert


@router.get("/devices", response_model=List[schemas.IoTDeviceOut])
def list_devices(db: Session = Depends(get_db)):
    return db.query(models.IoTDevice).order_by(models.IoTDevice.name.asc()).all()


@router.post("/devices", response_model=schemas.IoTDeviceOut, status_code=status.HTTP_201_CREATED)
def create_device(payload: schemas.IoTDeviceCreate, db: Session = Depends(get_db)):
    device = models.IoTDevice(**payload.dict(exclude_unset=True))
    db.add(device)
    db.commit()
    db.refresh(device)
    return device


@router.post("/devices/{device_id}/readings", response_model=schemas.IoTDeviceOut)
def report_reading(
    device_id: int,
    payload: schemas.IoTReadingIn,
    db: Session = Depends(get_db)
):
    device = _device_or_404(device_id, db)
    reading_ts = payload.recorded_at or datetime.utcnow()
    device.last_reading_value = payload.value
    device.last_reading_unit = payload.unit or device.last_reading_unit
    device.last_reported_at = reading_ts
    device.status = "online"

    alerts_to_emit: List[models.IoTAlert] = []
    if device.threshold_max is not None and payload.value > device.threshold_max:
        title = "Threshold exceeded"
        message = (
            f"{device.name} reported {payload.value}{payload.unit or ''}, exceeding max {device.threshold_max}."
        )
        alerts_to_emit.append(_create_alert(db, device, title, message, severity="danger"))
    elif device.threshold_min is not None and payload.value < device.threshold_min:
        title = "Reading below threshold"
        message = (
            f"{device.name} reported {payload.value}{payload.unit or ''}, below min {device.threshold_min}."
        )
        alerts_to_emit.append(_create_alert(db, device, title, message, severity="warning"))

    db.commit()
    db.refresh(device)
    for alert in alerts_to_emit:
        db.refresh(alert)
    return device


@router.get("/alerts", response_model=List[schemas.IoTAlertOut])
def list_alerts(only_open: bool = True, db: Session = Depends(get_db)):
    query = db.query(models.IoTAlert)
    if only_open:
        query = query.filter(models.IoTAlert.status == "open")
    return query.order_by(models.IoTAlert.created_at.desc()).all()


@router.post("/alerts/{alert_id}/ack", response_model=schemas.IoTAlertOut)
def acknowledge_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = _alert_or_404(alert_id, db)
    if alert.status != "acknowledged":
        alert.status = "acknowledged"
        alert.acknowledged_at = datetime.utcnow()
        alert.device.status = "online"
        db.add(alert)
        db.commit()
        db.refresh(alert)
    return alert


@router.get("/notifications", response_model=List[schemas.DashboardNotification])
def iot_notifications(limit: int = 10, db: Session = Depends(get_db)):
    alerts = (
        db.query(models.IoTAlert)
        .order_by(models.IoTAlert.created_at.desc())
        .limit(max(1, limit))
        .all()
    )
    notifications: List[schemas.DashboardNotification] = []
    for alert in alerts:
        created_at = alert.created_at or datetime.utcnow()
        device = alert.device
        title = f"{device.name}: {alert.title}" if device else alert.title
        notifications.append(
            schemas.DashboardNotification(
                id=f"iot-{alert.id}",
                title=title,
                body=alert.message,
                category="iot",
                severity=alert.severity or "info",
                action_label="Acknowledge" if alert.status == "open" else None,
                action_payload={"alert_id": alert.id, "device_id": alert.device_id},
                created_at=created_at,
            )
        )
    return notifications
