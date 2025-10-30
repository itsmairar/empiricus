from sqlalchemy import Column, String, DateTime
import uuid
from datetime import datetime
from app.db import Base


class Order(Base):
    __tablename__ = "orders"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    description = Column(String, nullable=False)
    status = Column(String, default="RECEIVED")
    created_at = Column(DateTime, default=datetime.utcnow)
