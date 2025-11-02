from sqlalchemy import Column, String, DateTime, ForeignKey, func
import uuid
from sqlalchemy.orm import relationship
from app.db import Base


class OrderEvent(Base):
    __tablename__ = "order_events"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    order_id = Column(String, ForeignKey("orders.id"), nullable=False)
    event_type = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    order = relationship("Order", back_populates="events")
