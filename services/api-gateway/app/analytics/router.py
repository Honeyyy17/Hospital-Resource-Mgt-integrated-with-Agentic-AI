"""Operational overview & analytics endpoints derived from persisted PostgreSQL data."""

import csv
from io import StringIO

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.bus import event_bus
from app.db import get_db
from app.security import CurrentUser, require_permission
from database.models import (
    AgentTrace,
    Appointment,
    ApprovalRequest,
    Bed,
    DailyReport,
    Doctor,
    OutboxEvent,
    OxygenInventory,
    OxygenTransaction,
    Patient,
    SymptomAssessment,
    Ventilator,
    VentilatorMaintenance,
    Ward,
)
from database.models.enums import (
    AppointmentStatus,
    ApprovalStatus,
    BedStatus,
    OxygenStatus,
    VentilatorStatus,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview")
def operational_overview(
    _user: CurrentUser = Depends(require_permission("alerts.read")),
    db: Session = Depends(get_db),
):
    total_patients = db.scalar(select(func.count(Patient.id))) or 0
    total_appointments = db.scalar(select(func.count(Appointment.id))) or 0
    beds = db.scalars(select(Bed)).all()
    wards = {w.id: w for w in db.scalars(select(Ward)).all()}
    available_beds = sum(1 for b in beds if b.status == BedStatus.AVAILABLE)
    occupied_beds = sum(1 for b in beds if b.status == BedStatus.OCCUPIED)

    icu_beds = [b for b in beds if wards.get(b.ward_id) and wards[b.ward_id].ward_type.value == "ICU"]
    icu_occupied = sum(1 for b in icu_beds if b.status == BedStatus.OCCUPIED)

    oxygen_items = db.scalars(select(OxygenInventory)).all()
    oxygen_low = sum(1 for o in oxygen_items if o.status in (OxygenStatus.LOW, OxygenStatus.EMPTY))

    vents = db.scalars(select(Ventilator)).all()
    vents_available = sum(1 for v in vents if v.status == VentilatorStatus.AVAILABLE)

    pending_approvals = (
        db.scalar(select(func.count(ApprovalRequest.id)).where(ApprovalRequest.status == ApprovalStatus.PENDING))
        or 0
    )

    ward_occupancy = []
    for w in wards.values():
        w_beds = [b for b in beds if b.ward_id == w.id]
        ward_occupancy.append(
            {
                "ward": w.name,
                "ward_type": w.ward_type.value,
                "total": len(w_beds),
                "occupied": sum(1 for b in w_beds if b.status == BedStatus.OCCUPIED),
                "available": sum(1 for b in w_beds if b.status == BedStatus.AVAILABLE),
            }
        )

    return {
        "kpis": {
            "total_patients": int(total_patients),
            "total_appointments": int(total_appointments),
            "available_beds": available_beds,
            "occupied_beds": occupied_beds,
            "total_beds": len(beds),
            "icu_occupied": icu_occupied,
            "icu_total": len(icu_beds),
            "oxygen_low_alerts": oxygen_low,
            "oxygen_items": len(oxygen_items),
            "available_ventilators": vents_available,
            "total_ventilators": len(vents),
            "pending_approvals": int(pending_approvals),
        },
        "ward_occupancy": ward_occupancy,
    }


@router.get("/summary")
def analytics_summary(
    _user: CurrentUser = Depends(require_permission("analytics.read")),
    db: Session = Depends(get_db),
):
    doctors = db.scalars(select(Doctor)).all()
    appts = db.scalars(select(Appointment)).all()
    traces = db.scalars(select(AgentTrace)).all()
    approvals = db.scalars(select(ApprovalRequest)).all()
    assessments = db.scalars(select(SymptomAssessment)).all()

    doc_counts: dict[str, int] = {}
    for a in appts:
        doc_counts[str(a.doctor_id)] = doc_counts.get(str(a.doctor_id), 0) + 1

    doctor_utilization = [
        {"doctor": d.full_name, "specialization": d.specialization, "appointments": doc_counts.get(str(d.id), 0)}
        for d in doctors
    ]

    agent_counts: dict[str, int] = {}
    for t in traces:
        agent_counts[t.agent_name.value] = agent_counts.get(t.agent_name.value, 0) + 1

    approval_stats: dict[str, int] = {}
    for ap in approvals:
        approval_stats[ap.status.value] = approval_stats.get(ap.status.value, 0) + 1

    triage_distribution: dict[str, int] = {}
    for s in assessments:
        triage_distribution[s.level] = triage_distribution.get(s.level, 0) + 1

    return {
        "doctor_utilization": doctor_utilization,
        "agent_activity": [{"agent": k, "count": v} for k, v in agent_counts.items()],
        "approval_statistics": [{"status": k, "count": v} for k, v in approval_stats.items()],
        "triage_distribution": [{"level": k, "count": v} for k, v in triage_distribution.items()],
    }


@router.get("/export.csv")
def export_analytics_csv(
    _user: CurrentUser = Depends(require_permission("analytics.read")),
    db: Session = Depends(get_db),
):
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(["booking_code", "status", "starts_at", "reason", "origin"])
    for a in db.scalars(select(Appointment).order_by(Appointment.created_at.desc()).limit(500)).all():
        writer.writerow([a.booking_code, a.status.value, a.starts_at.isoformat(), a.reason, a.origin.value])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="mediflow-analytics.csv"'},
    )


@router.get("/intelligence")
def hospital_intelligence(
    _user: CurrentUser = Depends(require_permission("analytics.read")),
    db: Session = Depends(get_db),
):
    beds = db.scalars(select(Bed)).all()
    appts = db.scalars(select(Appointment)).all()
    vents = db.scalars(select(Ventilator)).all()
    maint = db.scalars(select(VentilatorMaintenance)).all()
    o2_txns = db.scalars(select(OxygenTransaction).order_by(OxygenTransaction.created_at.desc()).limit(20)).all()

    total_beds = len(beds)
    occupied_beds = sum(1 for b in beds if b.status == BedStatus.OCCUPIED)
    occ_pct = round((occupied_beds / total_beds * 100), 1) if total_beds else 0.0
    projected_occ = min(100.0, round(occ_pct + 6.5, 1)) if total_beds else 0.0

    cancelled_appts = sum(1 for a in appts if a.status == AppointmentStatus.CANCELLED)
    cancel_rate = round((cancelled_appts / len(appts) * 100), 1) if appts else 0.0

    open_maint = [m for m in maint if m.completed_at is None]
    vents_maint = [v for v in vents if v.status == VentilatorStatus.MAINTENANCE]

    return {
        "predictive_bed_occupancy": {
            "current_pct": occ_pct,
            "projected_24h_pct": projected_occ,
            "surge_warning": projected_occ >= 85.0,
        },
        "cancellation_analytics": {
            "total_appointments": len(appts),
            "cancelled_count": cancelled_appts,
            "cancellation_rate_pct": cancel_rate,
        },
        "ventilator_maintenance_reminders": {
            "in_maintenance_count": len(vents_maint),
            "open_maintenance_records": len(open_maint),
            "assets": [v.asset_tag for v in vents_maint],
        },
        "oxygen_trend": [
            {
                "timestamp": t.created_at.isoformat(),
                "delta": float(t.quantity_delta),
                "balance_after": float(t.balance_after),
                "reason": t.reason,
            }
            for t in reversed(o2_txns)
        ],
    }


@router.post("/daily-report")
def generate_daily_report(
    _user: CurrentUser = Depends(require_permission("analytics.read")),
    db: Session = Depends(get_db),
):
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    total_appts = db.scalar(select(func.count(Appointment.id))) or 0
    total_beds = db.scalar(select(func.count(Bed.id))) or 0
    occ_beds = db.scalar(select(func.count(Bed.id)).where(Bed.status == BedStatus.OCCUPIED)) or 0
    pending_appr = db.scalar(select(func.count(ApprovalRequest.id)).where(ApprovalRequest.status == ApprovalStatus.PENDING)) or 0

    metrics_payload = {
        "date": today,
        "total_appointments": int(total_appts),
        "total_beds": int(total_beds),
        "occupied_beds": int(occ_beds),
        "pending_approvals": int(pending_appr),
    }
    summary = (
        f"Daily Intelligence ({today}): {total_appts} appointments, "
        f"{occ_beds}/{total_beds} beds occupied, {pending_appr} pending approvals."
    )

    existing = db.scalar(select(DailyReport).where(DailyReport.report_date == today))
    if existing is None:
        existing = DailyReport(report_date=today, summary=summary, metrics_json=metrics_payload)
        db.add(existing)
    else:
        existing.summary = summary
        existing.metrics_json = metrics_payload
    db.commit()
    db.refresh(existing)
    return {"id": str(existing.id), "report_date": existing.report_date, "summary": existing.summary, "metrics": existing.metrics_json}


@router.get("/daily-reports")
def list_daily_reports(
    _user: CurrentUser = Depends(require_permission("analytics.read")),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(DailyReport).order_by(DailyReport.report_date.desc()).limit(30)).all()
    return [
        {"id": str(r.id), "report_date": r.report_date, "summary": r.summary, "metrics": r.metrics_json}
        for r in rows
    ]


@router.get("/outbox")
def list_outbox_events(
    _user: CurrentUser = Depends(require_permission("audit.read")),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(OutboxEvent).order_by(OutboxEvent.created_at.desc()).limit(100)).all()
    return [
        {
            "id": str(r.id),
            "topic": r.topic,
            "aggregate_id": r.aggregate_id,
            "status": r.status,
            "attempts": r.attempts,
            "last_error": r.last_error,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/outbox/{outbox_id}/replay")
def replay_outbox_event(
    outbox_id: UUID,
    _user: CurrentUser = Depends(require_permission("audit.read")),
    db: Session = Depends(get_db),
):
    row = db.get(OutboxEvent, outbox_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Outbox event not found")
    env_payload = row.envelope_json.get("payload", {}) if isinstance(row.envelope_json, dict) else {}
    event_bus.publish(topic=row.topic, aggregate_id=row.aggregate_id, payload=env_payload)
    row.status = "PUBLISHED"
    row.attempts += 1
    row.published_at = datetime.now(timezone.utc)
    row.last_error = None
    db.commit()
    return {"id": str(row.id), "status": row.status, "attempts": row.attempts}
