"""Appointment booking, concurrency-safe locking, rescheduling, cancellation, and PDF export."""

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit_log import record_audit
from app.bus import event_bus
from app.db import get_db
from app.doctors.router import compute_doctor_slots
from app.pdf import generate_appointment_pdf
from app.redis_lock import SlotLockConflict, is_duplicate_alert, slot_lock
from app.security import CurrentUser, get_current_user
from app.storage import store_pdf
from database.models import Admission, Appointment, Bed, Department, Doctor, Notification, Patient, Ward
from database.models.enums import AdmissionStatus, AppointmentStatus, BedStatus, WardType
from mediflow_shared.triage import score_symptoms

router = APIRouter(prefix="/appointments", tags=["appointments"])


class CreateAppointmentRequest(BaseModel):
    doctor_id: UUID
    department_id: UUID | None = None
    patient_id: UUID | None = None
    starts_at: datetime
    reason: str = Field(default="Outpatient consultation", max_length=1000)
    idempotency_key: str | None = Field(default=None, max_length=80)


class RescheduleRequest(BaseModel):
    starts_at: datetime
    reason: str | None = Field(default=None, max_length=1000)


def _normalize_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _serialize_appointment(
    appt: Appointment,
    doctor: Doctor | None,
    dept: Department | None,
    patient: Patient | None,
) -> dict:
    return {
        "id": str(appt.id),
        "booking_code": appt.booking_code,
        "patient_id": str(appt.patient_id),
        "patient_name": patient.full_name if patient else "",
        "doctor_id": str(appt.doctor_id),
        "doctor_name": doctor.full_name if doctor else "",
        "specialization": doctor.specialization if doctor else "",
        "department_id": str(appt.department_id),
        "department_name": dept.name if dept else "",
        "starts_at": appt.starts_at.isoformat(),
        "ends_at": appt.ends_at.isoformat(),
        "status": appt.status.value,
        "reason": appt.reason,
        "origin": appt.origin.value,
        "created_at": appt.created_at.isoformat(),
    }


@router.get("/doctors/{doctor_id}/slots")
def appointment_doctor_slots(doctor_id: UUID, date: str, db: Session = Depends(get_db)):
    return {"doctor_id": str(doctor_id), "date": date, "slots": compute_doctor_slots(db, doctor_id, date)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_appointment(
    body: CreateAppointmentRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.account_type == "PATIENT":
        if "appointments.create_self" not in user.permissions:
            raise HTTPException(status_code=403, detail="Not permitted to create appointments")
        target_patient_id = user.account_id
    else:
        if "appointments.manage" not in user.permissions:
            raise HTTPException(status_code=403, detail="Missing appointments.manage permission")
        if body.patient_id is None:
            raise HTTPException(status_code=400, detail="patient_id is required when staff books an appointment")
        target_patient_id = body.patient_id

    if body.idempotency_key:
        existing_idem = db.scalar(
            select(Appointment).where(Appointment.idempotency_key == body.idempotency_key)
        )
        if existing_idem is not None:
            doc = db.get(Doctor, existing_idem.doctor_id)
            dept = db.get(Department, existing_idem.department_id)
            pat = db.get(Patient, existing_idem.patient_id)
            return _serialize_appointment(existing_idem, doc, dept, pat)

    doctor = db.get(Doctor, body.doctor_id)
    if doctor is None or not doctor.is_active:
        raise HTTPException(status_code=404, detail="Doctor not found or inactive")

    patient = db.get(Patient, target_patient_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found")

    dept_id = body.department_id or doctor.department_id
    dept = db.get(Department, dept_id)
    if dept is None:
        raise HTTPException(status_code=404, detail="Department not found")

    starts_at = _normalize_utc(body.starts_at)
    ends_at = starts_at + timedelta(minutes=doctor.consultation_minutes)

    try:
        with slot_lock(str(doctor.id), starts_at.isoformat()):
            conflict = db.scalar(
                select(Appointment).where(
                    Appointment.doctor_id == doctor.id,
                    Appointment.starts_at == starts_at,
                    Appointment.status.in_([AppointmentStatus.REQUESTED, AppointmentStatus.CONFIRMED]),
                )
            )
            if conflict is not None:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Appointment slot already booked")

            booking_code = f"MF-{uuid4().hex[:8].upper()}"
            appt = Appointment(
                booking_code=booking_code,
                patient_id=patient.id,
                doctor_id=doctor.id,
                department_id=dept.id,
                starts_at=starts_at,
                ends_at=ends_at,
                status=AppointmentStatus.CONFIRMED,
                reason=body.reason.strip(),
                idempotency_key=body.idempotency_key,
            )
            db.add(appt)
            try:
                db.flush()
            except IntegrityError as exc:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Concurrent booking conflict detected",
                ) from exc

            notif = Notification(
                recipient_type="PATIENT",
                recipient_id=patient.id,
                title=f"Appointment confirmed ({booking_code})",
                body=f"Your appointment with {doctor.full_name} is confirmed for {starts_at.isoformat()}.",
                category="APPOINTMENT",
            )
            db.add(notif)
            record_audit(
                db,
                actor_id=str(user.account_id),
                actor_type=user.account_type,
                action="appointment.create",
                entity_type="appointment",
                entity_id=str(appt.id),
                details={"booking_code": booking_code, "doctor_id": str(doctor.id)},
            )
            db.commit()
            db.refresh(appt)
    except SlotLockConflict as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    # Risk scoring (1-5) & agentic bed/alert coordination
    triage_res = score_symptoms(body.reason)
    risk_level = int(triage_res["risk_level"])
    assigned_bed_info: dict | None = None
    agent_trace_id: str | None = None

    if risk_level >= 3:
        from agents.orchestrator import DeterministicOrchestrator

        preferred_ward = WardType.ICU if risk_level >= 4 else WardType.GENERAL
        bed = db.scalar(
            select(Bed)
            .join(Ward, Bed.ward_id == Ward.id)
            .where(Bed.status == BedStatus.AVAILABLE, Ward.ward_type == preferred_ward)
        )
        if bed is None:
            bed = db.scalar(select(Bed).where(Bed.status == BedStatus.AVAILABLE))

        if bed is not None:
            ward = db.get(Ward, bed.ward_id)
            if risk_level >= 4:
                bed.status = BedStatus.OCCUPIED
                db.add(
                    Admission(
                        patient_id=patient.id,
                        bed_id=bed.id,
                        status=AdmissionStatus.ADMITTED,
                        admitted_at=datetime.now(timezone.utc),
                    )
                )
            else:
                bed.status = BedStatus.RESERVED
            assigned_bed_info = {
                "bed_id": str(bed.id),
                "bed_code": bed.bed_code,
                "ward_type": ward.ward_type.value if ward else "",
                "status": bed.status.value,
            }

        if risk_level == 5:
            bed_note = f" Assigned bed: {assigned_bed_info['bed_code']}." if assigned_bed_info else " No available bed — immediate ICU escalation needed."
            db.add(
                Notification(
                    recipient_type="STAFF_BROADCAST",
                    recipient_id=UUID("00000000-0000-0000-0000-000000000000"),
                    title=f"LEVEL 5 EMERGENCY ALERT: {patient.full_name}",
                    body=f"Booking {appt.booking_code} ({doctor.full_name}) — Symptoms: {body.reason}.{bed_note}",
                    category="LEVEL_5_EMERGENCY_ALERT",
                )
            )
            import anyio
            from app.ws import live_hub

            try:
                anyio.from_thread.run(
                    live_hub.broadcast,
                    "LEVEL_5_EMERGENCY_ALERT",
                    {
                        "booking_code": appt.booking_code,
                        "patient_name": patient.full_name,
                        "doctor_name": doctor.full_name,
                        "reason": body.reason,
                        "risk_level": 5,
                        "assigned_bed": assigned_bed_info,
                    },
                )
            except Exception:
                pass

        db.commit()
        orch = DeterministicOrchestrator(db=db, dedup_checker=is_duplicate_alert)
        orch_res = orch.run(
            prompt=body.reason,
            context={
                "symptoms": body.reason,
                "patient_id": str(patient.id),
                "check_resources": True,
                "ward_type": preferred_ward.value,
            },
            caller_role=user.role,
            caller_id=str(user.account_id),
        )
        agent_trace_id = orch_res.trace_id

    # Generate PDF confirmation and store in MinIO/local
    pdf_bytes = generate_appointment_pdf(
        booking_code=appt.booking_code,
        patient_name=patient.full_name,
        patient_email=patient.email,
        doctor_name=doctor.full_name,
        specialization=doctor.specialization,
        department_name=dept.name,
        starts_at_iso=appt.starts_at.isoformat(),
        ends_at_iso=appt.ends_at.isoformat(),
        status=appt.status.value,
        reason=appt.reason,
    )
    pdf_uri = store_pdf(f"{appt.booking_code}.pdf", pdf_bytes)

    event_bus.publish(
        topic="booking.created",
        aggregate_id=str(appt.id),
        actor_id=str(user.account_id),
        payload={
            "booking_id": str(appt.id),
            "booking_code": appt.booking_code,
            "patient_id": str(patient.id),
            "doctor_id": str(doctor.id),
            "starts_at": appt.starts_at.isoformat(),
            "risk_level": risk_level,
            "pdf_uri": pdf_uri,
        },
    )
    event_bus.publish(
        topic="slot.updated",
        aggregate_id=str(doctor.id),
        actor_id=str(user.account_id),
        payload={"doctor_id": str(doctor.id), "starts_at": appt.starts_at.isoformat(), "available": False},
    )

    return {
        **_serialize_appointment(appt, doctor, dept, patient),
        "pdf_uri": pdf_uri,
        "risk_level": risk_level,
        "risk_label": triage_res["risk_label"],
        "triage_level": triage_res["level"],
        "emergency_guidance": triage_res["emergency_guidance"],
        "assigned_bed": assigned_bed_info,
        "agent_trace_id": agent_trace_id,
    }


@router.get("")
def list_appointments(
    status_filter: str | None = None,
    doctor_id: UUID | None = None,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Appointment).order_by(Appointment.starts_at.desc()).limit(200)
    if user.account_type == "PATIENT":
        stmt = stmt.where(Appointment.patient_id == user.account_id)
    elif "appointments.read" not in user.permissions:
        raise HTTPException(status_code=403, detail="Missing appointments.read permission")

    if status_filter:
        stmt = stmt.where(Appointment.status == AppointmentStatus(status_filter.upper()))
    if doctor_id:
        stmt = stmt.where(Appointment.doctor_id == doctor_id)

    appts = db.scalars(stmt).all()
    doctors = {d.id: d for d in db.scalars(select(Doctor)).all()}
    depts = {d.id: d for d in db.scalars(select(Department)).all()}
    patients = {p.id: p for p in db.scalars(select(Patient)).all()}
    return [
        _serialize_appointment(a, doctors.get(a.doctor_id), depts.get(a.department_id), patients.get(a.patient_id))
        for a in appts
    ]


def _get_authorized_appointment(db: Session, booking_id: UUID, user: CurrentUser) -> Appointment:
    appt = db.get(Appointment, booking_id)
    if appt is None:
        raise HTTPException(status_code=404, detail="Appointment not found")
    if user.account_type == "PATIENT":
        if appt.patient_id != user.account_id:
            raise HTTPException(status_code=403, detail="Cannot access another patient's appointment")
    elif "appointments.read" not in user.permissions:
        raise HTTPException(status_code=403, detail="Missing appointments.read permission")
    return appt


@router.get("/{booking_id}")
def get_appointment(
    booking_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    appt = _get_authorized_appointment(db, booking_id, user)
    return _serialize_appointment(
        appt,
        db.get(Doctor, appt.doctor_id),
        db.get(Department, appt.department_id),
        db.get(Patient, appt.patient_id),
    )


@router.put("/{booking_id}/cancel")
def cancel_appointment(
    booking_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    appt = _get_authorized_appointment(db, booking_id, user)
    if user.account_type == "STAFF" and "appointments.manage" not in user.permissions:
        raise HTTPException(status_code=403, detail="Missing appointments.manage permission")
    if appt.status == AppointmentStatus.CANCELLED:
        raise HTTPException(status_code=400, detail="Appointment is already cancelled")

    appt.status = AppointmentStatus.CANCELLED
    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type=user.account_type,
        action="appointment.cancel",
        entity_type="appointment",
        entity_id=str(appt.id),
    )
    db.commit()
    event_bus.publish(
        topic="slot.updated",
        aggregate_id=str(appt.doctor_id),
        actor_id=str(user.account_id),
        payload={"doctor_id": str(appt.doctor_id), "starts_at": appt.starts_at.isoformat(), "available": True},
    )
    return {"id": str(appt.id), "status": appt.status.value}


@router.put("/{booking_id}/reschedule")
def reschedule_appointment(
    booking_id: UUID,
    body: RescheduleRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    old_appt = _get_authorized_appointment(db, booking_id, user)
    if user.account_type == "STAFF" and "appointments.manage" not in user.permissions:
        raise HTTPException(status_code=403, detail="Missing appointments.manage permission")
    if old_appt.status == AppointmentStatus.CANCELLED:
        raise HTTPException(status_code=400, detail="Cannot reschedule a cancelled appointment")

    doctor = db.get(Doctor, old_appt.doctor_id)
    if doctor is None:
        raise HTTPException(status_code=404, detail="Doctor not found")

    new_start = _normalize_utc(body.starts_at)
    new_end = new_start + timedelta(minutes=doctor.consultation_minutes)

    try:
        with slot_lock(str(doctor.id), new_start.isoformat()):
            conflict = db.scalar(
                select(Appointment).where(
                    Appointment.doctor_id == doctor.id,
                    Appointment.starts_at == new_start,
                    Appointment.status.in_([AppointmentStatus.REQUESTED, AppointmentStatus.CONFIRMED]),
                )
            )
            if conflict is not None:
                raise HTTPException(status_code=409, detail="Target slot already booked")

            old_appt.status = AppointmentStatus.RESCHEDULED
            new_appt = Appointment(
                booking_code=f"MF-{uuid4().hex[:8].upper()}",
                patient_id=old_appt.patient_id,
                doctor_id=old_appt.doctor_id,
                department_id=old_appt.department_id,
                starts_at=new_start,
                ends_at=new_end,
                status=AppointmentStatus.CONFIRMED,
                reason=body.reason or old_appt.reason,
                rescheduled_from_id=old_appt.id,
            )
            db.add(new_appt)
            db.flush()
            record_audit(
                db,
                actor_id=str(user.account_id),
                actor_type=user.account_type,
                action="appointment.reschedule",
                entity_type="appointment",
                entity_id=str(new_appt.id),
                details={"from_id": str(old_appt.id)},
            )
            db.commit()
            db.refresh(new_appt)
    except SlotLockConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return _serialize_appointment(
        new_appt,
        doctor,
        db.get(Department, new_appt.department_id),
        db.get(Patient, new_appt.patient_id),
    )


@router.get("/{booking_id}/confirmation-pdf")
def download_confirmation_pdf(
    booking_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    appt = _get_authorized_appointment(db, booking_id, user)
    doctor = db.get(Doctor, appt.doctor_id)
    dept = db.get(Department, appt.department_id)
    patient = db.get(Patient, appt.patient_id)
    pdf_bytes = generate_appointment_pdf(
        booking_code=appt.booking_code,
        patient_name=patient.full_name if patient else "",
        patient_email=patient.email if patient else "",
        doctor_name=doctor.full_name if doctor else "",
        specialization=doctor.specialization if doctor else "",
        department_name=dept.name if dept else "",
        starts_at_iso=appt.starts_at.isoformat(),
        ends_at_iso=appt.ends_at.isoformat(),
        status=appt.status.value,
        reason=appt.reason,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{appt.booking_code}.pdf"'},
    )
