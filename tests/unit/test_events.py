from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from mediflow_shared.config import KAFKA_TOPICS, SCHEMA_VERSION
from mediflow_shared.events import EventEnvelope, assert_known_topic


def test_topics_are_the_ten_agreed_names():
    assert KAFKA_TOPICS == (
        "booking.created",
        "triage.scored",
        "slot.updated",
        "bed.updated",
        "oxygen.updated",
        "ventilator.updated",
        "resource.alert",
        "agent.traces",
        "approval.updated",
        "notification.created",
    )
    assert len(set(KAFKA_TOPICS)) == 10


def test_envelope_accepts_a_valid_event():
    event = EventEnvelope(
        event_type="booking.created",
        correlation_id=uuid4(),
        aggregate_id="booking-1",
        actor_id="patient-1",
        payload={"booking_code": "MF-1"},
        timestamp=datetime.now(timezone.utc),
    )
    assert event.schema_version == SCHEMA_VERSION
    assert event.payload["booking_code"] == "MF-1"


def test_envelope_rejects_unknown_fields_and_versions():
    with pytest.raises(ValidationError):
        EventEnvelope(
            event_type="booking.created",
            correlation_id=uuid4(),
            aggregate_id="booking-1",
            payload={},
            chain_of_thought="hidden",
        )
    with pytest.raises(ValidationError):
        EventEnvelope(
            event_type="booking.created",
            schema_version="2.0",
            correlation_id=uuid4(),
            aggregate_id="booking-1",
            payload={},
        )


def test_unknown_topic_is_rejected():
    with pytest.raises(ValueError):
        assert_known_topic("agents.hidden")
