from fastapi import FastAPI
from app.api.orders import router as orders_router
from app.db import Base, engine

app = FastAPI(title="Order Processing System")

Base.metadata.create_all(bind=engine)

app.include_router(orders_router, prefix="/orders")


@app.get("/healthz")
def healthz():
    return {"status": "ok"}
