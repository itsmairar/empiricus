import os
from fastapi import FastAPI
from app.api.orders import router as orders_router
from app.db import Base, engine

from app.models.order import Order
from app.models.order_event import OrderEvent
from app.models.outbox_event import OutboxEvent
from app.models.processed_message import ProcessedMessage

app = FastAPI(
    title="Order Processing System",
    docs_url="/docs",
    openapi_url="/openapi.json",
)

ENABLE_METRICS = os.getenv("ENABLE_METRICS", "1") in ("1", "true", "True")

if ENABLE_METRICS:
    try:
        from prometheus_fastapi_instrumentator import Instrumentator
        Instrumentator().instrument(app).expose(
            app, endpoint="/metrics", include_in_schema=False
        )
    except Exception as e:
        print(f"[metrics] desabilitado: {e}")

Base.metadata.create_all(bind=engine)

app.include_router(orders_router, prefix="/orders")


@app.get("/healthz")
def healthz():
    return {"status": "ok"}
