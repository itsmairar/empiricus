import os
import time
import json
from datetime import datetime, timezone

import pika
from app.db import SessionLocal
from app.models.outbox_event import OutboxEvent

RABBIT_HOST = os.getenv("RABBIT_HOST", os.getenv("RABBIT_URL", "rabbit"))
RABBIT_USER = os.getenv("RABBIT_USER", "guest")
RABBIT_PASS = os.getenv("RABBIT_PASS", "guest")

EXCHANGE = "orders"
ROUTING_KEY = "events"
DLX = "orders.dlx"
DLQ = "orders.dlq"
QUEUE = "orders"


def _open_channel():
    params = pika.ConnectionParameters(
        host=RABBIT_HOST,
        credentials=pika.PlainCredentials(RABBIT_USER, RABBIT_PASS),
        heartbeat=30,
        blocked_connection_timeout=30,
    )
    conn = pika.BlockingConnection(params)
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

    ch.confirm_delivery()
    return conn, ch


def _publish_one(ch, evt: OutboxEvent):
    body = json.dumps({
        "aggregate_id": evt.aggregate_id,
        "event_type": evt.event_type,
        "payload": evt.payload,
        "occurred_at": evt.created_at.isoformat() if evt.created_at else None,
    }).encode("utf-8")

    props = pika.BasicProperties(
        content_type="application/json",
        delivery_mode=2,
        message_id=evt.id,
    )

    ch.basic_publish(
        exchange=EXCHANGE,
        routing_key=ROUTING_KEY,
        body=body,
        properties=props,
        mandatory=True,
    )


def publish_outbox_forever():
    conn = ch = None
    while True:
        try:
            if ch is None or ch.is_closed:
                if conn and conn.is_open:
                    try:
                        conn.close()
                    except Exception:
                        pass
                conn, ch = _open_channel()

            db = SessionLocal()
            try:
                batch = (
                    db.query(OutboxEvent)
                    .filter(OutboxEvent.published_at.is_(None))
                    .order_by(OutboxEvent.created_at.asc())
                    .limit(10)
                    .all()
                )
                if not batch:
                    time.sleep(1.0)
                    continue

                for evt in batch:
                    try:
                        _publish_one(ch, evt)
                        evt.published_at = datetime.now(timezone.utc)
                        evt.message_id = evt.id
                        db.commit()
                        print(f"[publisher] Published event {evt.id}")
                    except pika.exceptions.UnroutableError:
                        print(f"[publisher] Unroutable: {evt.id}")
                        time.sleep(1)
                    except Exception as e:
                        db.rollback()
                        print(f"[publisher] Error publishing {evt.id}: {e}")
                        time.sleep(1)

            finally:
                db.close()
        except Exception as e:
            print(f"[publisher] erro de conexão: {e}")
            time.sleep(2)


def main():
    publish_outbox_forever()


if __name__ == "__main__":
    main()
