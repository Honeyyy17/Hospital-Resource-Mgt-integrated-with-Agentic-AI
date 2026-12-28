"""Shared EventBus instance for the API gateway."""

from app.config import settings
from mediflow_shared.kafka import EventBus

event_bus = EventBus(
    bootstrap_servers=settings.kafka_bootstrap_servers,
    enabled=settings.kafka_enabled,
)
