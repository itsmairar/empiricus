import hashlib
import json
import logging
import os
import time
from datetime import datetime, timezone

import pika
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models.order import Order
from app.models.order_event import OrderEvent
from app.models.outbox_event import OutboxEvent
from app.models.processed_message import ProcessedMessage
from app.services.order_service import STATUS_PIPELINE

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("order_worker")

RABBIT_HOST = os.getenv("RABBIT_HOST", os.getenv("RABBIT_URL", "rabbit"))
RABBIT_USER = os.getenv("RABBIT_USER", "guest")
RABBIT_PASS = os.getenv("RABBIT_PASS", "guest")

EXCHANGE = "orders"
QUEUE = "orders"
DLX = "orders.dlx"
DLQ = "orders.dlq"
ROUTING_KEY = "events"


def _setup_channel():
    params = pika.ConnectionParameters(
        host=RABBIT_HOST,
        credentials=pika.PlainCredentials(RABBIT_USER, RABBIT_PASS),
        heartbeat=30,
        blocked_connection_timeout=30,
    )
    attempt = 0
    while True:
        try:
            conn = pika.BlockingConnection(params)
            break
        except Exception as e:
            attempt += 1
            wait = min(30, 2 ** attempt)
            logger.warning(f"RabbitMQ connection retry {attempt}: {e}. Waiting {wait}s")
            time.sleep(wait)
    ch = conn.channel()

    ch.exchange_declare(exchange=EXCHANGE, exchange_type="direct", durable=True)
    ch.exchange_declare(exchange=DLX, exchange_type="direct", durable=True)

    ch.queue_declare(
        queue=QUEUE,
        durable=True,
        arguments={
            "x-dead-letter-exchange": DLX,
            "x-dead-letter-routing-key": DLQ,
        },
    )
    ch.queue_bind(exchange=EXCHANGE, queue=QUEUE, routing_key=ROUTING_KEY)

    ch.queue_declare(queue=DLQ, durable=True)
    ch.queue_bind(exchange=DLX, queue=DLQ, routing_key=DLQ)

    ch.basic_qos(prefetch_count=1)
    return conn, ch


def _already_processed(db: Session, message_id: str) -> bool:
    if not message_id:
        return False
    return db.query(ProcessedMessage).filter(ProcessedMessage.message_id == message_id).first() is not None


def _mark_processed(db: Session, message_id: str):
    if not message_id:
        return
    db.add(ProcessedMessage(message_id=message_id))


def _append_event_and_outbox(db: Session, order: Order, evt_type: str):
    db.add(OrderEvent(order_id=order.id, event_type=evt_type))
    db.add(OutboxEvent(
        aggregate_id=order.id,
        event_type=evt_type,
        payload={"order_id": order.id, "status": evt_type},
    ))


def _advance_status(current: str) -> str | None:
    try:
        idx = STATUS_PIPELINE.index(current)
    except ValueError:
        logger.warning(f"Status {current} not in pipeline, defaulting to PICKING")
        return "PICKING"
    if idx + 1 < len(STATUS_PIPELINE):
        nxt = STATUS_PIPELINE[idx + 1]
        return nxt
    return None


def _process_order(db: Session, order_id: str):
    order = db.query(Order).filter(Order.id == order_id).with_for_update().one_or_none()
    if not order:
        raise RuntimeError(f"Order {order_id} not found")
    nxt = _advance_status(order.status)
    if not nxt:
        logger.info(f"Order {order_id} already at final status {order.status}")
        return
    order.status = nxt
    order.updated_at = datetime.now(timezone.utc)
    _append_event_and_outbox(db, order, nxt)
    logger.info(f"Order {order_id} advanced to {nxt}")


def _callback(ch, method, properties, body):
    db = SessionLocal()
    try:
        message_id = getattr(properties, "message_id", None)

        if not message_id:
            message_id = hashlib.md5(body).hexdigest()

        logger.info(f"Received message {message_id}")
        if _already_processed(db, message_id):
            logger.info(f"Message {message_id} already processed")
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return
        data = json.loads(body.decode("utf-8"))
        order_id = data.get("aggregate_id") or data.get("order_id")
        if not order_id:
            logger.error("Invalid message: no order_id")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            return

        _process_order(db, order_id)
        _mark_processed(db, message_id)
        db.commit()
        ch.basic_ack(delivery_tag=method.delivery_tag)
        logger.info(f"Message {message_id} processed successfully")

        time.sleep(2)

    except Exception as e:
        db.rollback()
        logger.error(f"Error processing message: {e}")
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
    finally:
        db.close()


def main():
    conn, ch = _setup_channel()
    try:
        ch.basic_consume(queue=QUEUE, on_message_callback=_callback, auto_ack=False)
        logger.info("Worker started, consuming messages...")
        ch.start_consuming()
    except KeyboardInterrupt:
        logger.info("Worker stopped")
    finally:
        try:
            ch.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
