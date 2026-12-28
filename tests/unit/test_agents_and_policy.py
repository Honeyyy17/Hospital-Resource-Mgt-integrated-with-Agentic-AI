from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from agents.policy import evaluate_action_policy, verify_human_reviewer
from agents.providers import OllamaProvider
from agents.tools.hospital_tools import build_tool_registry
from agents.tools.registry import UnauthorizedToolError
from database.models import Base
from mediflow_shared.consumer import IdempotentConsumer
from mediflow_shared.events import EventEnvelope


def test_tool_allowlist_blocks_cross_agent_calls():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        reg = build_tool_registry(db)
        with pytest.raises(UnauthorizedToolError):
            reg.invoke("TriageAgent", "get_bed_inventory")
        with pytest.raises(UnauthorizedToolError):
            reg.invoke("ResourceBrokerAgent", "symptom_assessment", symptoms="fever")
        with pytest.raises(UnauthorizedToolError):
            reg.invoke("SafetyAgent", "create_booking_proposal", patient_id="1", doctor_id="2", starts_at_iso="2026-01-01T10:00:00Z", reason="test")


def test_policy_engine_blocks_unknown_actions_and_agent_self_approval():
    denied = evaluate_action_policy(action_type="delete.hospital", requesting_agent="ResourceBrokerAgent")
    assert denied.allowed is False
    assert denied.decision == "DENY"

    wrong_agent = evaluate_action_policy(action_type="bed.assign", requesting_agent="TriageAgent")
    assert wrong_agent.allowed is False

    ok, msg = verify_human_reviewer(
        reviewer_id="SafetyAgent",
        reviewer_role="ADMIN",
        action_type="bed.assign",
        requesting_agent="ResourceBrokerAgent",
    )
    assert ok is False
    assert "cannot approve" in msg.lower()

    ok_role, _ = verify_human_reviewer(
        reviewer_id=str(uuid4()),
        reviewer_role="RECEPTIONIST",
        action_type="bed.assign",
        requesting_agent="ResourceBrokerAgent",
    )
    assert ok_role is False

    ok_human, _ = verify_human_reviewer(
        reviewer_id=str(uuid4()),
        reviewer_role="RESOURCE_MANAGER",
        action_type="bed.assign",
        requesting_agent="ResourceBrokerAgent",
    )
    assert ok_human is True


def test_ollama_provider_falls_back_gracefully_when_offline():
    provider = OllamaProvider(base_url="http://127.0.0.1:19999")
    resp = provider.generate_explanation("Check beds", {"summary": "4 of 6 beds available."})
    assert resp.used_fallback is True
    assert "4 of 6 beds" in resp.text


def test_consumer_idempotency_skips_duplicate_event_ids():
    processed = []
    consumer = IdempotentConsumer(
        service_name="test-consumer",
        topics=["booking.created"],
        group_id="test-group",
        handler=lambda env, _bus: processed.append(str(env.event_id)),
    )
    raw = EventEnvelope(
        event_type="booking.created",
        correlation_id=uuid4(),
        aggregate_id="appt-1",
        payload={"booking_code": "MF-1"},
    ).model_dump(mode="json")
    assert consumer.process_raw(raw) is True
    assert consumer.process_raw(raw) is False
    assert len(processed) == 1
