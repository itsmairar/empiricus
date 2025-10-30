import json
import os
import pika
from pika.exceptions import AMQPConnectionError

RABBIT_HOST = os.getenv("RABBIT_URL", "rabbit")
RABBIT_USER = os.getenv("RABBIT_USER", "guest")
RABBIT_PASS = os.getenv("RABBIT_PASS", "guest")
QUEUE = "orders_queue"


def _get_connection_channel():
    creds = pika.PlainCredentials(RABBIT_USER, RABBIT_PASS)
    params = pika.ConnectionParameters(
        host=RABBIT_HOST,
        credentials=creds,
        heartbeat=30,
        blocked_connection_timeout=300,
        connection_attempts=3,
        retry_delay=2,
    )
    connection = pika.BlockingConnection(params)
    channel = connection.channel()
    channel.queue_declare(queue=QUEUE, durable=True)
    return connection, channel


def publish_event(event: dict):
    connection = None
    try:
        connection, channel = _get_connection_channel()
        channel.basic_publish(
            exchange="",
            routing_key=QUEUE,
            body=json.dumps(event),
            properties=pika.BasicProperties(delivery_mode=2),
        )
    finally:
        if connection and connection.is_open:
            connection.close()
