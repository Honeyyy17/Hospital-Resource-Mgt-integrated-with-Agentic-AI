"""Shared Kafka consumer runner with idempotency, retry, DLQ, and graceful shutdown."""

import json
import logging
import os
import signal
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
for entry in (ROOT, ROOT / "packages" / "shared"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from mediflow_shared.events import EventEnvelope  # noqa: E402
from mediflow_shared.kafka import EventBus  # noqa: E402

logger = logging.getLogger("mediflow.consumer")


class IdempotentConsumer:
    def __init__(
        self,
        *,
        service_name: str,
        topics: list[str],
        group_id: str,
        handler: Callable[[EventEnvelope, EventBus], None],
    ) -> None:
        self.service_name = service_name
        self.topics = topics
        self.group_id = group_id
        self.handler = handler
        self._running = True
        self._seen_event_ids: set[str] = set()
        self.bootstrap = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
        self.bus = EventBus(bootstrap_servers=self.bootstrap, enabled=True)

        signal.signal(signal.SIGTERM, self._stop)
        signal.signal(signal.SIGINT, self._stop)

    def _stop(self, *_args) -> None:
        logger.info("%s shutting down gracefully...", self.service_name)
        self._running = False

    def process_raw(self, raw_value: dict[str, Any]) -> bool:
        envelope = EventEnvelope.model_validate(raw_value)
        eid = str(envelope.event_id)
        if eid in self._seen_event_ids:
            logger.debug("%s skipping duplicate event_id=%s", self.service_name, eid)
            return False
        self.handler(envelope, self.bus)
        self._seen_event_ids.add(eid)
        if len(self._seen_event_ids) > 10000:
            self._seen_event_ids.clear()
        return True

    def run_forever(self) -> None:
        from kafka import KafkaConsumer, KafkaProducer

        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
        dlq_producer = KafkaProducer(
            bootstrap_servers=[s.strip() for s in self.bootstrap.split(",")],
            value_serializer=lambda v: json.dumps(v, default=str).encode("utf-8"),
        )
        while self._running:
            try:
                consumer = KafkaConsumer(
                    *self.topics,
                    bootstrap_servers=[s.strip() for s in self.bootstrap.split(",")],
                    group_id=self.group_id,
                    auto_offset_reset="earliest",
                    enable_auto_commit=True,
                    value_deserializer=lambda b: json.loads(b.decode("utf-8")),
                    consumer_timeout_ms=1000,
                )
                logger.info("%s subscribed to %s", self.service_name, self.topics)
                while self._running:
                    for msg in consumer:
                        if not self._running:
                            break
                        for attempt in range(3):
                            try:
                                self.process_raw(msg.value)
                                break
                            except Exception as exc:
                                if attempt == 2:
                                    logger.exception("%s sending event to DLQ: %s", self.service_name, exc)
                                    dlq_producer.send(f"dlq.{msg.topic}", value={"error": str(exc), "event": msg.value})
                                else:
                                    time.sleep(0.5 * (attempt + 1))
                consumer.close()
            except Exception as exc:
                logger.warning("%s Kafka connection retry in 3s: %s", self.service_name, exc)
                time.sleep(3)
        dlq_producer.close()
