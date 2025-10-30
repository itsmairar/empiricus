from sqlalchemy import Column, String, DateTime, JSON, ForeignKey
from datetime import datetime
import uuid
from app.db import Base


class OrderEvent(Base):
    __tablename__ = "order_events"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    order_id = Column(String, ForeignKey("orders.id"), nullable=False)
    event_type = Column(String, nullable=False)
    payload = Column(JSON, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
