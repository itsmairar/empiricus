from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from app.db import get_db
from app.services.order_service import create_order, get_order_status, get_order_events

router = APIRouter()


class OrderRequest(BaseModel):
    description: str = Field(..., min_length=1)


@router.post("/", status_code=201)
def create(
    request: OrderRequest,
    db: Session = Depends(get_db),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")
):
    order_id = create_order(request.description, db, idempotency_key=idempotency_key)
    return {"order_id": order_id}


@router.get("/{order_id}")
def status(order_id: UUID, db: Session = Depends(get_db)):
    order = get_order_status(str(order_id), db)
    if not order:
        raise HTTPException(404, "Order not found")
    return {
        "id": order.id,
        "description": order.description,
        "status": order.status,
        "created_at": order.created_at,
        "updated_at": order.updated_at,
        "idempotency_key": order.idempotency_key,
    }


@router.get("/{order_id}/events")
def events(order_id: UUID, db: Session = Depends(get_db)):
    return get_order_events(str(order_id), db)
