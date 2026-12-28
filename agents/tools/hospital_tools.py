"""Concrete tool implementations bound to a SQLAlchemy Session."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from agents.policy import evaluate_action_policy
from agents.tools.registry import ToolRegistry
from database.models import (
    Appointment,
    ApprovalRequest,
    AuditLog,
    Bed,
    Department,
    Doctor,
    Notification,
    OxygenInventory,
    Ventilator,
    Ward,
)
from database.models.enums import (
    ApprovalStatus,
    BedStatus,
    OxygenStatus,
    ProposingAgent,
    RiskCategory,
    VentilatorStatus,
)
from mediflow_shared.rbac import permissions_for
from mediflow_shared.triage import score_symptoms


def build_tool_registry(db: Session, dedup_checker=None) -> ToolRegistry:
    registry = ToolRegistry()

    # --- ClinicalAgent tools ---
    def symptom_assessment(symptoms: str, duration: str = "", context: str = "") -> dict:
        return score_symptoms(symptoms, duration, context)

    def patient_history_lookup(patient_id: str) -> dict:
        appts = db.scalars(select(Appointment).where(Appointment.patient_id == UUID(patient_id)).limit(5)).all()
        return {"patient_id": patient_id, "recent_appointments": len(appts)}

    def guideline_retriever(level: str) -> dict:
        guides = {
            "EMERGENCY": "Immediate clinical evaluation required; do not delay care.",
            "HIGH": "Same-day urgent clinical review recommended.",
            "MODERATE": "Outpatient consultation within 24-48 hours.",
            "LOW": "Routine outpatient follow-up or self-monitoring.",
        }
        return {"level": level, "guideline": guides.get(level, guides["LOW"])}

    def search_doctors(specialization: str = "", department_code: str = "") -> list[dict]:
        stmt = select(Doctor).where(Doctor.is_active.is_(True))
        if specialization:
            stmt = stmt.where(Doctor.specialization.ilike(f"%{specialization}%"))
        if department_code:
            dept = db.scalar(select(Department).where(Department.code == department_code.upper()))
            if dept is not None:
                stmt = stmt.where(Doctor.department_id == dept.id)
        docs = db.scalars(stmt.limit(10)).all()
        depts = {d.id: d.name for d in db.scalars(select(Department)).all()}
        return [
            {
                "id": str(d.id),
                "full_name": d.full_name,
                "specialization": d.specialization,
                "department_name": depts.get(d.department_id, ""),
                "consultation_minutes": d.consultation_minutes,
            }
            for d in docs
        ]

    def get_doctor_details(doctor_id: str) -> dict | None:
        doc = db.get(Doctor, UUID(doctor_id))
        if doc is None:
            return None
        return {
            "id": str(doc.id),
            "full_name": doc.full_name,
            "specialization": doc.specialization,
            "consultation_minutes": doc.consultation_minutes,
            "is_active": doc.is_active,
        }

    def search_appointment_slots(doctor_id: str, date_str: str) -> list[dict]:
        return [{"doctor_id": doctor_id, "date": date_str, "slot": f"{date_str}T10:00:00+00:00", "available": True}]

    def check_appointment_availability(doctor_id: str, starts_at_iso: str) -> dict:
        dt = datetime.fromisoformat(starts_at_iso)
        existing = db.scalar(
            select(Appointment).where(
                Appointment.doctor_id == UUID(doctor_id),
                Appointment.starts_at == dt,
            )
        )
        return {"available": existing is None, "doctor_id": doctor_id, "starts_at": starts_at_iso}

    def create_booking_proposal(patient_id: str, doctor_id: str, starts_at_iso: str, reason: str) -> dict:
        return {
            "action_type": "booking.create",
            "patient_id": patient_id,
            "doctor_id": doctor_id,
            "starts_at": starts_at_iso,
            "reason": reason,
        }

    def get_patient_appointments(patient_id: str) -> list[dict]:
        rows = db.scalars(
            select(Appointment).where(Appointment.patient_id == UUID(patient_id)).limit(10)
        ).all()
        return [
            {
                "id": str(a.id),
                "booking_code": a.booking_code,
                "status": a.status.value,
                "starts_at": a.starts_at.isoformat(),
            }
            for a in rows
        ]

    # --- ResourceAgent tools ---
    def get_bed_inventory(ward_type: str = "") -> dict:
        wards = {w.id: w for w in db.scalars(select(Ward)).all()}
        beds = db.scalars(select(Bed)).all()
        filtered = [
            b for b in beds if not ward_type or (wards.get(b.ward_id) and wards[b.ward_id].ward_type.value == ward_type.upper())
        ]
        available = [b for b in filtered if b.status == BedStatus.AVAILABLE]
        occupied = [b for b in filtered if b.status == BedStatus.OCCUPIED]
        return {
            "total": len(filtered),
            "available": len(available),
            "occupied": len(occupied),
            "utilization_pct": round((len(occupied) / len(filtered) * 100), 1) if filtered else 0.0,
            "available_bed_ids": [str(b.id) for b in available[:5]],
        }

    def get_ward_occupancy() -> list[dict]:
        wards = db.scalars(select(Ward)).all()
        beds = db.scalars(select(Bed)).all()
        out = []
        for w in wards:
            wb = [b for b in beds if b.ward_id == w.id]
            occ = sum(1 for b in wb if b.status == BedStatus.OCCUPIED)
            out.append(
                {
                    "ward_name": w.name,
                    "ward_type": w.ward_type.value,
                    "total": len(wb),
                    "occupied": occ,
                    "available": sum(1 for b in wb if b.status == BedStatus.AVAILABLE),
                }
            )
        return out

    def get_oxygen_inventory() -> dict:
        items = db.scalars(select(OxygenInventory)).all()
        low = [i for i in items if i.status in (OxygenStatus.LOW, OxygenStatus.EMPTY)]
        return {
            "total_items": len(items),
            "low_or_empty_count": len(low),
            "items": [
                {
                    "id": str(i.id),
                    "name": i.name,
                    "item_type": i.item_type.value,
                    "available": float(i.available),
                    "capacity": float(i.capacity),
                    "status": i.status.value,
                }
                for i in items
            ],
        }

    def get_ventilator_inventory() -> dict:
        vents = db.scalars(select(Ventilator)).all()
        return {
            "total": len(vents),
            "available": sum(1 for v in vents if v.status == VentilatorStatus.AVAILABLE),
            "in_use": sum(1 for v in vents if v.status == VentilatorStatus.IN_USE),
            "maintenance": sum(1 for v in vents if v.status == VentilatorStatus.MAINTENANCE),
        }

    def get_resource_history() -> dict:
        return {"source": "postgresql", "status": "ok"}

    def forecast_resource_demand(horizon_hours: int = 24) -> dict:
        bed_inv = get_bed_inventory()
        util = bed_inv["utilization_pct"]
        projected = min(100.0, round(util + 6.5, 1)) if bed_inv["total"] else 0.0
        return {
            "horizon_hours": horizon_hours,
            "current_utilization_pct": util,
            "projected_utilization_pct": projected,
            "surge_risk": projected >= 85.0,
        }

    def create_resource_proposal(action_type: str, reference: str, reason: str, facts: dict) -> dict:
        return {
            "action_type": action_type,
            "reference": reference,
            "reason": reason,
            "supporting_facts": facts,
        }

    def detect_bottlenecks() -> dict:
        bed_inv = get_bed_inventory()
        o2_inv = get_oxygen_inventory()
        vent_inv = get_ventilator_inventory()
        bottlenecks = []
        if bed_inv["utilization_pct"] >= 80.0:
            bottlenecks.append("High bed occupancy (>=80%)")
        if o2_inv["low_or_empty_count"] > 0:
            bottlenecks.append(f"{o2_inv['low_or_empty_count']} low oxygen asset(s)")
        if vent_inv["total"] > 0 and vent_inv["available"] <= 1:
            bottlenecks.append("Critical ventilator reserve (<=1 available)")
        return {"bottlenecks": bottlenecks, "count": len(bottlenecks)}

    def staff_directory(role_filter: str = "") -> list[dict]:
        from database.models import HospitalStaff, Role

        roles = {r.id: r.name for r in db.scalars(select(Role)).all()}
        staff = db.scalars(select(HospitalStaff).where(HospitalStaff.is_active.is_(True))).all()
        out = []
        for s in staff:
            rname = roles.get(s.role_id, "")
            if role_filter and rname != role_filter.upper():
                continue
            out.append({"id": str(s.id), "full_name": s.full_name, "role": rname})
        return out

    def escalate_alert(title: str, body: str) -> dict:
        return route_hospital_alert(title=f"[ESCALATED] {title}", body=body, category="ESCALATED_ALERT")

    def detect_resource_conflicts() -> dict:
        pending = db.scalars(
            select(ApprovalRequest).where(ApprovalRequest.status == ApprovalStatus.PENDING)
        ).all()
        refs: dict[str, int] = {}
        for p in pending:
            if p.reference:
                refs[p.reference] = refs.get(p.reference, 0) + 1
        conflicts = [ref for ref, cnt in refs.items() if cnt > 1]
        return {"pending_count": len(pending), "conflicting_references": conflicts}

    # --- SafetyAgent tools ---
    def validate_action(action_type: str, requesting_agent: str) -> dict:
        decision = evaluate_action_policy(action_type=action_type, requesting_agent=requesting_agent)
        return {
            "allowed": decision.allowed,
            "decision": decision.decision,
            "risk_category": decision.risk_category,
            "requires_approval": decision.requires_approval,
            "reason": decision.reason,
        }

    def check_user_permissions(role: str, required_permission: str) -> dict:
        try:
            perms = permissions_for(role)
            return {"authorized": required_permission in perms, "role": role}
        except ValueError:
            return {"authorized": False, "role": role}

    def evaluate_policy(action_type: str, requesting_agent: str, caller_role: str | None = None) -> dict:
        d = evaluate_action_policy(
            action_type=action_type,
            requesting_agent=requesting_agent,
            caller_role=caller_role,
        )
        return {
            "allowed": d.allowed,
            "decision": d.decision,
            "risk_category": d.risk_category,
            "requires_approval": d.requires_approval,
            "required_permission": d.required_permission,
            "reason": d.reason,
        }

    def create_approval_request(
        action_type: str,
        requesting_agent: str,
        reference: str,
        reason: str,
        supporting_facts: dict,
        risk_category: str,
        trace_id: str,
        idempotency_key: str | None = None,
    ) -> dict:
        idem = idempotency_key or f"appr-{uuid4().hex[:12]}"
        req = ApprovalRequest(
            action_type=action_type,
            requesting_agent=ProposingAgent(requesting_agent),
            reference=reference,
            reason=reason,
            supporting_facts=supporting_facts,
            risk_category=RiskCategory(risk_category),
            status=ApprovalStatus.PENDING,
            idempotency_key=idem,
            trace_id=trace_id,
            requested_at=datetime.now(timezone.utc),
        )
        db.add(req)
        db.flush()
        return {"approval_id": str(req.id), "status": req.status.value, "idempotency_key": idem}

    def check_duplicate_alert(dedup_key: str) -> bool:
        if dedup_checker is not None:
            return bool(dedup_checker(dedup_key))
        return False

    def route_hospital_alert(title: str, body: str, category: str = "RESOURCE_ALERT") -> dict:
        notif = Notification(
            recipient_type="STAFF_BROADCAST",
            recipient_id=UUID("00000000-0000-0000-0000-000000000000"),
            title=title[:160],
            body=body,
            category=category,
        )
        db.add(notif)
        db.flush()
        return {"notification_id": str(notif.id), "title": notif.title}

    def record_audit_event(actor_id: str | None, actor_type: str, action: str, entity_type: str, entity_id: str | None, details: dict) -> dict:
        entry = AuditLog(
            actor_id=actor_id,
            actor_type=actor_type,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
        )
        db.add(entry)
        db.flush()
        return {"audit_id": str(entry.id)}

    def execute_approved_action(approval_id: str) -> dict:
        return {"approval_id": approval_id, "delegated_to": "approval_executor"}

    for fn in (
        symptom_assessment,
        patient_history_lookup,
        guideline_retriever,
        search_doctors,
        get_doctor_details,
        search_appointment_slots,
        check_appointment_availability,
        create_booking_proposal,
        get_patient_appointments,
        get_bed_inventory,
        get_ward_occupancy,
        get_oxygen_inventory,
        get_ventilator_inventory,
        get_resource_history,
        forecast_resource_demand,
        create_resource_proposal,
        detect_resource_conflicts,
        detect_bottlenecks,
        staff_directory,
        escalate_alert,
        validate_action,
        check_user_permissions,
        evaluate_policy,
        create_approval_request,
        check_duplicate_alert,
        route_hospital_alert,
        record_audit_event,
        execute_approved_action,
    ):
        registry.register(fn.__name__, fn)

    return registry
