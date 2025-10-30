from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db import get_db
from app.services.order_service import (
    create_order,
    get_order_status,
    get_order_events
)
from pydantic import BaseModel

router = APIRouter()


class OrderRequest(BaseModel):
    description: str


@router.post("/")
def create(request: OrderRequest, db: Session = Depends(get_db)):
    order_id = create_order(request.description, db)
    return {"order_id": order_id}


@router.get("/{order_id}")
def status(order_id: str, db: Session = Depends(get_db)):
    order = get_order_status(order_id, db)
    if not order:
        raise HTTPException(404, "Order not found")
    return order


@router.get("/{order_id}/events")
def events(order_id: str, db: Session = Depends(get_db)):
    return get_order_events(order_id, db)
