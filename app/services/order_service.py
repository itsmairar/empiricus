from sqlalchemy.orm import Session
from datetime import datetime, timezone
from app.models.order import Order
from app.models.order_event import OrderEvent
from app.models.outbox_event import OutboxEvent

STATUS_PIPELINE = ["RECEIVED", "PICKING", "IN_TRANSIT", "DELIVERED"]


def _append_outbox(db: Session, order_id: str, event_type: str, payload: dict):
    db.add(OutboxEvent(
        aggregate_id=order_id,
        event_type=event_type,
        payload=payload,
    ))


def create_order(description: str, db: Session, idempotency_key: str | None = None) -> str:
    if idempotency_key:
        existing = db.query(Order).filter_by(idempotency_key=idempotency_key).first()
        if existing:
            return existing.id
    order = Order(
        description=description,
        status="RECEIVED",
        idempotency_key=idempotency_key,
        updated_at=datetime.now(timezone.utc)
    )
    db.add(order)
    db.flush()
    db.add(OrderEvent(order_id=order.id, event_type="RECEIVED"))
    _append_outbox(db, order.id, "ORDER_RECEIVED", {"order_id": order.id, "description": description})
    db.commit()
    return order.id


def get_order_status(order_id: str, db: Session):
    return db.query(Order).filter_by(id=order_id).first()


def get_order_events(order_id: str, db: Session):
    q = db.query(OrderEvent).filter_by(order_id=order_id).order_by(OrderEvent.created_at.asc())
    return [{"event_type": e.event_type, "created_at": e.created_at} for e in q]
