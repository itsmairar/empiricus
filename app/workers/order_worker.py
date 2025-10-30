import os
import json
import time
import pika
from pika.exceptions import AMQPConnectionError
from sqlalchemy.orm import Session
from app.db import SessionLocal
from app.services.order_service import update_status

QUEUE = "orders_queue"
RABBIT_HOST = os.getenv("RABBIT_URL")
RABBIT_USER = os.getenv("RABBIT_USER")
RABBIT_PASS = os.getenv("RABBIT_PASS")

STATUS_FLOW = {
    "ORDER_RECEIVED": "SEPARATION",
    "SEPARATION": "TRANSPORTING",
    "TRANSPORTING": "DELIVERED",
}


def _connect_with_retry(max_tries: int = 15, base_delay: float = 1.5):
    creds = pika.PlainCredentials(RABBIT_USER, RABBIT_PASS)
    params = pika.ConnectionParameters(
        host=RABBIT_HOST,
        credentials=creds,
        heartbeat=30,
        blocked_connection_timeout=300,
        connection_attempts=1,
        retry_delay=0,
    )

    attempt = 0
    while True:
        try:
            connection = pika.BlockingConnection(params)
            channel = connection.channel()
            channel.queue_declare(queue=QUEUE, durable=True)
            return connection, channel
        except AMQPConnectionError as e:
            attempt += 1
            if attempt >= max_tries:
                raise
            delay = min(30, base_delay * (2 ** (attempt - 1)))
            print(f"[worker] RabbitMQ unavailable ({attempt}/{max_tries}): {e}. "
                  f"Trying again in {delay:.1f}s...")
            time.sleep(delay)


def callback(ch, method, properties, body):
    data = json.loads(body)
    order_id = data["order_id"]
    event_type = data["event_type"]

    next_status = STATUS_FLOW.get(event_type)
    if not next_status:
        ch.basic_ack(delivery_tag=method.delivery_tag)
        return

    time.sleep(2)

    db: Session = SessionLocal()
    try:
        update_status(order_id, next_status, db)
    finally:
        db.close()

    ch.basic_ack(delivery_tag=method.delivery_tag)


def start_worker():
    connection, channel = _connect_with_retry()
    channel.basic_qos(prefetch_count=1)
    channel.basic_consume(queue=QUEUE, on_message_callback=callback)
    print("Worker waiting for events")
    channel.start_consuming()


if __name__ == "__main__":
    start_worker()
