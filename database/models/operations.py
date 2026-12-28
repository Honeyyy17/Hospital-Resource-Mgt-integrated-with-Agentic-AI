import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON, Uuid

from database.models.base import Base, created_at, uuid_pk
from database.models.enums import ApprovalStatus, ProposingAgent, RiskCategory, TraceActor, TraceStatus


def _enum(kind: type, length: int = 32) -> Enum:
    return Enum(kind, native_enum=False, length=length, validate_strings=True)


class AgentTrace(Base):
    __tablename__ = "agent_traces"

    id: Mapped[uuid.UUID] = uuid_pk()
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    agent_name: Mapped[TraceActor] = mapped_column(_enum(TraceActor, 32), nullable=False, index=True)
    input_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    tool_calls: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    tool_results: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    proposed_action: Mapped[dict | None] = mapped_column(JSON)
    policy_result: Mapped[str | None] = mapped_column(String(64))
    approval_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("approval_requests.id")
    )
    execution_status: Mapped[TraceStatus] = mapped_column(
        _enum(TraceStatus, 32), default=TraceStatus.RECORDED, nullable=False
    )
    created_at: Mapped[datetime] = created_at()


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id: Mapped[uuid.UUID] = uuid_pk()
    action_type: Mapped[str] = mapped_column(String(80), nullable=False)
    requesting_agent: Mapped[ProposingAgent] = mapped_column(_enum(ProposingAgent, 32), nullable=False)
    reference: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_facts: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    risk_category: Mapped[RiskCategory] = mapped_column(_enum(RiskCategory), nullable=False)
    status: Mapped[ApprovalStatus] = mapped_column(
        _enum(ApprovalStatus), default=ApprovalStatus.PENDING, nullable=False, index=True
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(80), unique=True)
    trace_id: Mapped[str | None] = mapped_column(String(64), index=True)
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hospital_staff.id")
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditLog(Base):
    """Append-only. PostgreSQL rejects UPDATE and DELETE through a trigger."""

    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = uuid_pk()
    actor_id: Mapped[str | None] = mapped_column(String(64))
    actor_type: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = created_at()


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = uuid_pk()
    recipient_type: Mapped[str] = mapped_column(String(32), nullable=False)
    recipient_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class OutboxEvent(Base):
    """Transactional outbox for reliable Kafka publishing and failed-event replay."""

    __tablename__ = "outbox_events"

    id: Mapped[uuid.UUID] = uuid_pk()
    topic: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    aggregate_id: Mapped[str] = mapped_column(String(120), nullable=False)
    envelope_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False, index=True)
    attempts: Mapped[int] = mapped_column(default=0, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class DailyReport(Base):
    """Persisted daily hospital intelligence summary."""

    __tablename__ = "daily_reports"

    id: Mapped[uuid.UUID] = uuid_pk()
    report_date: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = created_at()
