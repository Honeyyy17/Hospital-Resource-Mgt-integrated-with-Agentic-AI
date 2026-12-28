"""Kafka producer/consumer helpers with graceful offline fallback."""

import json
import logging
from typing import Any
from uuid import UUID, uuid4

from mediflow_shared.events import EventEnvelope, assert_known_topic

logger = logging.getLogger("mediflow.kafka")


class EventBus:
    """Publishes validated EventEnvelope v1.0 messages to Kafka when enabled."""

    def __init__(self, bootstrap_servers: str = "", enabled: bool = False) -> None:
        self.bootstrap_servers = bootstrap_servers
        self.enabled = enabled and bool(bootstrap_servers)
        self._producer = None
        self.published_history: list[dict[str, Any]] = []

    def _get_producer(self):
        if not self.enabled:
            return None
        if self._producer is not None:
            return self._producer
        try:
            from kafka import KafkaProducer

            self._producer = KafkaProducer(
                bootstrap_servers=[s.strip() for s in self.bootstrap_servers.split(",") if s.strip()],
                value_serializer=lambda v: json.dumps(v, default=str).encode("utf-8"),
                key_serializer=lambda k: k.encode("utf-8") if k else None,
                request_timeout_ms=3000,
                max_block_ms=3000,
            )
            return self._producer
        except Exception as exc:
            logger.warning("Kafka producer unavailable (%s); continuing with PostgreSQL-authoritative mode.", exc)
            return None

    def publish(
        self,
        *,
        topic: str,
        aggregate_id: str,
        payload: dict[str, Any],
        actor_id: str | None = None,
        correlation_id: UUID | None = None,
    ) -> EventEnvelope:
        assert_known_topic(topic)
        envelope = EventEnvelope(
            event_type=topic,
            correlation_id=correlation_id or uuid4(),
            aggregate_id=aggregate_id,
            actor_id=actor_id,
            payload=payload,
        )
        data = envelope.model_dump(mode="json")
        self.published_history.append(data)
        if len(self.published_history) > 200:
            self.published_history = self.published_history[-200:]

        producer = self._get_producer()
        if producer is not None:
            try:
                producer.send(topic, key=aggregate_id, value=data)
                producer.flush(timeout=2)
            except Exception as exc:
                logger.warning("Failed to publish event %s to Kafka topic %s: %s", envelope.event_id, topic, exc)
        return envelope
