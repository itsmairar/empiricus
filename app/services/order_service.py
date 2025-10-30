from sqlalchemy.orm import Session
from app.models.order import Order
from app.models.order_event import OrderEvent
from app.services.outbox_publisher import publish_outbox_events


def create_order(description: str, db: Session):
    order = Order(description=description)
    db.add(order)
    db.commit()
    db.refresh(order)

    event = OrderEvent(
        order_id=order.id,
        event_type="ORDER_RECEIVED",
        payload={"description": description},
    )
    db.add(event)
    db.commit()

    publish_outbox_events(db)

    return order.id


def update_status(order_id: str, status: str, db: Session):
    order = db.query(Order).get(order_id)
    order.status = status
    db.add(order)

    event = OrderEvent(
        order_id=order_id,
        event_type=status,
        payload={"status": status},
    )
    db.add(event)

    db.commit()
    publish_outbox_events(db)


def get_order_status(order_id: str, db: Session):
    order = db.query(Order).get(order_id)
    if not order:
        return None
    return {"order_id": order.id, "status": order.status}


def get_order_events(order_id: str, db: Session):
    events = db.query(OrderEvent).filter_by(order_id=order_id).all()
    return [{"event": e.event_type, "payload": e.payload, "timestamp": e.timestamp} for e in events]
