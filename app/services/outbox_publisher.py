from sqlalchemy.orm import Session
from app.models.order_event import OrderEvent
from app.services.event_bus import publish_event


def publish_outbox_events(db: Session):
    events = db.query(OrderEvent).filter().all()

    for event in events:
        publish_event({
            "order_id": event.order_id,
            "event_type": event.event_type,
            "payload": event.payload,
        })
