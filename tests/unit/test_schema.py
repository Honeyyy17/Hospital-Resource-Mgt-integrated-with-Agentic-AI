from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from database.models import AgentTrace, Base, Patient
from database.models.enums import DataOrigin, RiskCategory, TraceStatus
from database.models.operations import ApprovalRequest
from database.models.enums import ProposingAgent

REQUIRED_TABLES = {
    "patients",
    "hospital_staff",
    "roles",
    "permissions",
    "doctors",
    "departments",
    "doctor_schedules",
    "appointments",
    "symptom_assessments",
    "wards",
    "beds",
    "admissions",
    "oxygen_inventory",
    "oxygen_transactions",
    "ventilators",
    "ventilator_maintenance",
    "agent_traces",
    "approval_requests",
    "audit_logs",
    "notifications",
    "role_permissions",
    "password_reset_tokens",
}


@pytest.fixture()
def session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        yield db


def test_metadata_creates_the_operational_tables():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    names = set(inspect(engine).get_table_names())
    assert REQUIRED_TABLES <= names


def test_new_patient_defaults_to_live_origin(session: Session):
    patient = Patient(
        email="ada@example.com",
        password_hash="not-a-real-hash",
        full_name="Ada Lovelace",
    )
    session.add(patient)
    session.commit()
    assert patient.origin == DataOrigin.LIVE


def test_trace_rejects_an_unknown_actor(session: Session):
    session.add(
        AgentTrace(
            trace_id="t-1",
            request_id="r-1",
            agent_name="HiddenAgent",
            execution_status=TraceStatus.RECORDED,
        )
    )
    with pytest.raises((StatementError, IntegrityError, LookupError)):
        session.commit()


def test_known_agents_can_be_recorded(session: Session):
    approval = ApprovalRequest(
        action_type="bed.assign",
        requesting_agent=ProposingAgent.RESOURCE_BROKER,
        reason="ICU bed requested for an admitted patient",
        risk_category=RiskCategory.HIGH,
        requested_at=datetime.now(timezone.utc),
        idempotency_key="approval-1",
    )
    session.add(approval)
    session.flush()
    session.add(
        AgentTrace(
            trace_id="t-2",
            request_id="r-2",
            agent_name="ResourceBrokerAgent",
            approval_id=approval.id,
            execution_status=TraceStatus.PENDING_APPROVAL,
            input_summary="Bed request for ward ICU.",
        )
    )
    session.commit()
    assert session.query(AgentTrace).one().agent_name.value == "ResourceBrokerAgent"


def test_duplicate_approval_idempotency_key_is_rejected(session: Session):
    now = datetime.now(timezone.utc)
    session.add(
        ApprovalRequest(
            action_type="oxygen.refill",
            requesting_agent=ProposingAgent.RESOURCE_BROKER,
            reason="Cylinder bank below threshold",
            risk_category=RiskCategory.MEDIUM,
            requested_at=now,
            idempotency_key="same-key",
        )
    )
    session.commit()
    session.add(
        ApprovalRequest(
            action_type="oxygen.refill",
            requesting_agent=ProposingAgent.RESOURCE_BROKER,
            reason="Repeated proposal",
            risk_category=RiskCategory.MEDIUM,
            requested_at=now,
            idempotency_key="same-key",
        )
    )
    with pytest.raises(IntegrityError):
        session.commit()
