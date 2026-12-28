"""Versioned event contract. Kafka is a transport; PostgreSQL remains authoritative."""

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from mediflow_shared.config import KAFKA_TOPICS, SCHEMA_VERSION


class EventEnvelope(BaseModel):
    """EventEnvelope v1.0. Extra fields are rejected so producers cannot drift silently."""

    model_config = ConfigDict(extra="forbid")

    event_id: UUID = Field(default_factory=uuid4)
    event_type: str = Field(min_length=1, max_length=120)
    schema_version: str = Field(default=SCHEMA_VERSION, pattern=r"^1\.0$")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    correlation_id: UUID
    aggregate_id: str = Field(min_length=1, max_length=120)
    actor_id: str | None = Field(default=None, max_length=120)
    payload: dict[str, Any]


def assert_known_topic(topic: str) -> str:
    if topic not in KAFKA_TOPICS:
        known = ", ".join(KAFKA_TOPICS)
        raise ValueError(f"Unknown topic '{topic}'. Expected one of: {known}")
    return topic
