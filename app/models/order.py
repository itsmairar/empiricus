from sqlalchemy import Column, String, DateTime, func
from sqlalchemy.orm import relationship
from app.db import Base
import uuid


class Order(Base):
    __tablename__ = "orders"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    description = Column(String, nullable=False)
    status = Column(String, nullable=False, default="RECEIVED")
    idempotency_key = Column(String, nullable=True, unique=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False)
    events = relationship("OrderEvent", back_populates="order")
