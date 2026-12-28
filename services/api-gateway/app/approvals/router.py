"""Human-in-the-loop Approval Center endpoints & idempotent execution."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from agents.policy import verify_human_reviewer
from app.audit_log import record_audit
from app.bus import event_bus
from app.db import get_db
from app.security import CurrentUser, get_current_user, require_permission
from database.models import (
    Admission,
    AgentTrace,
    Appointment,
    ApprovalRequest,
    Bed,
    Doctor,
    OxygenInventory,
    OxygenTransaction,
    Ventilator,
)
from database.models.enums import (
    AdmissionStatus,
    AppointmentStatus,
    ApprovalStatus,
    BedStatus,
    OxygenStatus,
    TraceStatus,
    VentilatorStatus,
)

router = APIRouter(prefix="/agents/approvals", tags=["approvals"])


class RejectRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


def _execute_action(db: Session, approval: ApprovalRequest, reviewer: CurrentUser) -> dict:
    """Execute an approved action atomically after rechecking state."""
    facts = approval.supporting_facts or {}
    action = approval.action_type

    if action == "bed.assign":
        bed_id = facts.get("bed_id")
        patient_id = facts.get("patient_id")
        if not bed_id or not patient_id:
            raise HTTPException(status_code=400, detail="Missing bed_id or patient_id in proposal")
        bed = db.get(Bed, UUID(str(bed_id)))
        if bed is None or bed.status not in (BedStatus.AVAILABLE, BedStatus.RESERVED):
            raise HTTPException(status_code=409, detail="Bed is no longer available")
        bed.status = BedStatus.OCCUPIED
        adm = Admission(
            patient_id=UUID(str(patient_id)),
            bed_id=bed.id,
            status=AdmissionStatus.ADMITTED,
            admitted_at=datetime.now(timezone.utc),
        )
        db.add(adm)
        return {"executed": "bed.assign", "bed_id": str(bed.id)}

    if action == "oxygen.refill":
        item_id = facts.get("item", {}).get("id") or facts.get("item_id")
        if item_id:
            item = db.get(OxygenInventory, UUID(str(item_id)))
            if item is None:
                raise HTTPException(status_code=404, detail="Oxygen item not found")
            delta = min(item.capacity - item.available, Decimal(str(facts.get("quantity_delta", 20))))
            if delta > 0:
                item.available += delta
                item.status = OxygenStatus.IN_SERVICE
                db.add(
                    OxygenTransaction(
                        inventory_id=item.id,
                        quantity_delta=delta,
                        balance_after=item.available,
                        reason=f"Approved refill ({approval.id})",
                        actor_id=reviewer.account_id,
                    )
                )
            return {"executed": "oxygen.refill", "item_id": str(item.id), "available": float(item.available)}
        return {"executed": "oxygen.refill", "status": "acknowledged"}

    if action == "ventilator.assign":
        vent_id = facts.get("ventilator_id")
        if vent_id:
            vent = db.get(Ventilator, UUID(str(vent_id)))
            if vent is None or vent.status != VentilatorStatus.AVAILABLE:
                raise HTTPException(status_code=409, detail="Ventilator is no longer available")
            vent.status = VentilatorStatus.IN_USE
            return {"executed": "ventilator.assign", "ventilator_id": str(vent.id)}
        return {"executed": "ventilator.assign", "status": "acknowledged"}

    if action == "booking.create":
        doctor_id = facts.get("doctor_id")
        patient_id = facts.get("patient_id")
        starts_at_str = facts.get("starts_at")
        if doctor_id and patient_id and starts_at_str:
            doc = db.get(Doctor, UUID(str(doctor_id)))
            if doc is None:
                raise HTTPException(status_code=404, detail="Doctor not found")
            starts_at = datetime.fromisoformat(str(starts_at_str))
            if starts_at.tzinfo is None:
                starts_at = starts_at.replace(tzinfo=timezone.utc)
            appt = Appointment(
                booking_code=f"MF-{uuid4().hex[:8].upper()}",
                patient_id=UUID(str(patient_id)),
                doctor_id=doc.id,
                department_id=doc.department_id,
                starts_at=starts_at,
                ends_at=starts_at + timedelta(minutes=doc.consultation_minutes),
                status=AppointmentStatus.CONFIRMED,
                reason=str(facts.get("reason") or approval.reason),
                idempotency_key=f"appr-exec-{approval.id}",
            )
            db.add(appt)
            return {"executed": "booking.create", "booking_code": appt.booking_code}

    return {"executed": action, "status": "completed"}


@router.get("")
def list_approvals(
    status_filter: str | None = None,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if (
        "approvals.review_clinical" not in user.permissions
        and "approvals.review_resource" not in user.permissions
        and "agents.read" not in user.permissions
    ):
        raise HTTPException(status_code=403, detail="Not permitted to view approvals")

    stmt = select(ApprovalRequest).order_by(ApprovalRequest.requested_at.desc()).limit(100)
    if status_filter:
        stmt = stmt.where(ApprovalRequest.status == ApprovalStatus(status_filter.upper()))
    rows = db.scalars(stmt).all()
    return [
        {
            "id": str(r.id),
            "action_type": r.action_type,
            "requesting_agent": r.requesting_agent.value,
            "reference": r.reference,
            "reason": r.reason,
            "supporting_facts": r.supporting_facts,
            "risk_category": r.risk_category.value,
            "status": r.status.value,
            "trace_id": r.trace_id,
            "reviewer_id": str(r.reviewer_id) if r.reviewer_id else None,
            "rejection_reason": r.rejection_reason,
            "requested_at": r.requested_at.isoformat(),
            "reviewed_at": r.reviewed_at.isoformat() if r.reviewed_at else None,
            "executed_at": r.executed_at.isoformat() if r.executed_at else None,
        }
        for r in rows
    ]


@router.post("/{approval_id}/approve")
def approve_request(
    approval_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.account_type != "STAFF":
        raise HTTPException(status_code=403, detail="Only authorized hospital staff can approve requests")

    req = db.get(ApprovalRequest, approval_id)
    if req is None:
        raise HTTPException(status_code=404, detail="Approval request not found")

    if req.status != ApprovalStatus.PENDING:
        raise HTTPException(
            status_code=409,
            detail=f"Approval request is already {req.status.value} and cannot be approved or re-executed.",
        )

    ok, msg = verify_human_reviewer(
        reviewer_id=str(user.account_id),
        reviewer_role=user.role,
        action_type=req.action_type,
        requesting_agent=req.requesting_agent.value,
    )
    if not ok:
        raise HTTPException(status_code=403, detail=msg)

    now = datetime.now(timezone.utc)
    req.status = ApprovalStatus.APPROVED
    req.reviewer_id = user.account_id
    req.reviewed_at = now
    db.flush()

    exec_result = _execute_action(db, req, user)
    req.status = ApprovalStatus.EXECUTED
    req.executed_at = datetime.now(timezone.utc)

    if req.trace_id:
        traces = db.scalars(select(AgentTrace).where(AgentTrace.trace_id == req.trace_id)).all()
        for t in traces:
            if t.approval_id == req.id:
                t.execution_status = TraceStatus.EXECUTED

    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="approval.executed",
        entity_type="approval_request",
        entity_id=str(req.id),
        details={"action_type": req.action_type, "result": exec_result},
    )
    db.commit()

    event_bus.publish(
        topic="approval.updated",
        aggregate_id=str(req.id),
        actor_id=str(user.account_id),
        payload={"approval_id": str(req.id), "status": req.status.value, "action_type": req.action_type},
    )
    return {
        "id": str(req.id),
        "status": req.status.value,
        "reviewer_id": str(req.reviewer_id),
        "executed_at": req.executed_at.isoformat(),
        "execution_result": exec_result,
    }


@router.post("/{approval_id}/reject")
def reject_request(
    approval_id: UUID,
    body: RejectRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.account_type != "STAFF":
        raise HTTPException(status_code=403, detail="Only authorized hospital staff can reject requests")

    req = db.get(ApprovalRequest, approval_id)
    if req is None:
        raise HTTPException(status_code=404, detail="Approval request not found")

    if req.status != ApprovalStatus.PENDING:
        raise HTTPException(
            status_code=409,
            detail=f"Approval request is already {req.status.value}.",
        )

    ok, msg = verify_human_reviewer(
        reviewer_id=str(user.account_id),
        reviewer_role=user.role,
        action_type=req.action_type,
        requesting_agent=req.requesting_agent.value,
    )
    if not ok:
        raise HTTPException(status_code=403, detail=msg)

    req.status = ApprovalStatus.REJECTED
    req.reviewer_id = user.account_id
    req.reviewed_at = datetime.now(timezone.utc)
    req.rejection_reason = body.reason.strip()

    if req.trace_id:
        traces = db.scalars(select(AgentTrace).where(AgentTrace.trace_id == req.trace_id)).all()
        for t in traces:
            if t.approval_id == req.id:
                t.execution_status = TraceStatus.REJECTED

    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="approval.rejected",
        entity_type="approval_request",
        entity_id=str(req.id),
        details={"reason": req.rejection_reason},
    )
    db.commit()

    event_bus.publish(
        topic="approval.updated",
        aggregate_id=str(req.id),
        actor_id=str(user.account_id),
        payload={"approval_id": str(req.id), "status": req.status.value},
    )
    return {
        "id": str(req.id),
        "status": req.status.value,
        "rejection_reason": req.rejection_reason,
        "reviewed_at": req.reviewed_at.isoformat(),
    }


@router.post("/{approval_id}/expire")
def expire_request(
    approval_id: UUID,
    user: CurrentUser = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
):
    req = db.get(ApprovalRequest, approval_id)
    if req is None:
        raise HTTPException(status_code=404, detail="Approval request not found")
    if req.status != ApprovalStatus.PENDING:
        raise HTTPException(status_code=409, detail=f"Cannot expire request in status {req.status.value}")
    req.status = ApprovalStatus.EXPIRED
    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="approval.expired",
        entity_type="approval_request",
        entity_id=str(req.id),
    )
    db.commit()
    return {"id": str(req.id), "status": req.status.value}
