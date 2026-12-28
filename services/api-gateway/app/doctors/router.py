"""Departments, doctors, and schedule management endpoints."""

from datetime import datetime, time, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit_log import record_audit
from app.db import get_db
from app.security import CurrentUser, require_permission
from database.models import Appointment, Department, Doctor, DoctorSchedule
from database.models.enums import AppointmentStatus

router = APIRouter(tags=["doctors"])


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    code: str = Field(min_length=2, max_length=32)
    description: str = ""


class DoctorCreate(BaseModel):
    department_id: UUID
    full_name: str = Field(min_length=2, max_length=160)
    specialization: str = Field(min_length=2, max_length=120)
    biography: str = ""
    consultation_minutes: int = Field(default=20, ge=10, le=120)


class DoctorUpdate(BaseModel):
    department_id: UUID | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    specialization: str | None = Field(default=None, min_length=2, max_length=120)
    biography: str | None = None
    consultation_minutes: int | None = Field(default=None, ge=10, le=120)
    is_active: bool | None = None


class ScheduleCreate(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    start_time: time
    end_time: time
    slot_minutes: int = Field(default=20, ge=10, le=120)


@router.get("/departments")
def list_departments(db: Session = Depends(get_db)):
    rows = db.scalars(select(Department).order_by(Department.name)).all()
    return [
        {
            "id": str(d.id),
            "name": d.name,
            "code": d.code,
            "description": d.description,
        }
        for d in rows
    ]


@router.post("/departments", status_code=status.HTTP_201_CREATED)
def create_department(
    body: DepartmentCreate,
    user: CurrentUser = Depends(require_permission("doctors.manage")),
    db: Session = Depends(get_db),
):
    dept = Department(name=body.name.strip(), code=body.code.strip().upper(), description=body.description)
    db.add(dept)
    db.flush()
    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="department.create",
        entity_type="department",
        entity_id=str(dept.id),
    )
    db.commit()
    db.refresh(dept)
    return {"id": str(dept.id), "name": dept.name, "code": dept.code, "description": dept.description}


@router.get("/doctors")
def list_doctors(
    department_id: UUID | None = None,
    specialization: str | None = None,
    search: str | None = None,
    include_inactive: bool = False,
    db: Session = Depends(get_db),
):
    stmt = select(Doctor).order_by(Doctor.full_name)
    if not include_inactive:
        stmt = stmt.where(Doctor.is_active.is_(True))
    if department_id is not None:
        stmt = stmt.where(Doctor.department_id == department_id)
    if specialization:
        stmt = stmt.where(Doctor.specialization.ilike(f"%{specialization.strip()}%"))
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where((Doctor.full_name.ilike(term)) | (Doctor.specialization.ilike(term)))

    doctors = db.scalars(stmt).all()
    depts = {d.id: d for d in db.scalars(select(Department)).all()}
    counts = dict(
        db.execute(
            select(Appointment.doctor_id, func.count(Appointment.id)).group_by(Appointment.doctor_id)
        ).all()
    )
    return [
        {
            "id": str(doc.id),
            "department_id": str(doc.department_id),
            "department_name": depts[doc.department_id].name if doc.department_id in depts else "",
            "full_name": doc.full_name,
            "specialization": doc.specialization,
            "biography": doc.biography,
            "consultation_minutes": doc.consultation_minutes,
            "is_active": doc.is_active,
            "appointment_count": int(counts.get(doc.id, 0)),
            "origin": doc.origin.value,
        }
        for doc in doctors
    ]


@router.get("/doctors/{doctor_id}")
def get_doctor(doctor_id: UUID, db: Session = Depends(get_db)):
    doc = db.get(Doctor, doctor_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Doctor not found")
    dept = db.get(Department, doc.department_id)
    schedules = db.scalars(
        select(DoctorSchedule).where(DoctorSchedule.doctor_id == doctor_id).order_by(DoctorSchedule.day_of_week)
    ).all()
    return {
        "id": str(doc.id),
        "department_id": str(doc.department_id),
        "department_name": dept.name if dept else "",
        "full_name": doc.full_name,
        "specialization": doc.specialization,
        "biography": doc.biography,
        "consultation_minutes": doc.consultation_minutes,
        "is_active": doc.is_active,
        "schedules": [
            {
                "id": str(s.id),
                "day_of_week": s.day_of_week,
                "start_time": s.start_time.isoformat(),
                "end_time": s.end_time.isoformat(),
                "slot_minutes": s.slot_minutes,
            }
            for s in schedules
        ],
    }


@router.post("/doctors", status_code=status.HTTP_201_CREATED)
def create_doctor(
    body: DoctorCreate,
    user: CurrentUser = Depends(require_permission("doctors.manage")),
    db: Session = Depends(get_db),
):
    if db.get(Department, body.department_id) is None:
        raise HTTPException(status_code=404, detail="Department not found")
    doc = Doctor(
        department_id=body.department_id,
        full_name=body.full_name.strip(),
        specialization=body.specialization.strip(),
        biography=body.biography,
        consultation_minutes=body.consultation_minutes,
    )
    db.add(doc)
    db.flush()
    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="doctor.create",
        entity_type="doctor",
        entity_id=str(doc.id),
    )
    db.commit()
    db.refresh(doc)
    return {"id": str(doc.id), "full_name": doc.full_name, "specialization": doc.specialization}


@router.put("/doctors/{doctor_id}")
def update_doctor(
    doctor_id: UUID,
    body: DoctorUpdate,
    user: CurrentUser = Depends(require_permission("doctors.manage")),
    db: Session = Depends(get_db),
):
    doc = db.get(Doctor, doctor_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Doctor not found")
    for field in ("department_id", "full_name", "specialization", "biography", "consultation_minutes", "is_active"):
        val = getattr(body, field)
        if val is not None:
            setattr(doc, field, val)
    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="doctor.update",
        entity_type="doctor",
        entity_id=str(doc.id),
    )
    db.commit()
    db.refresh(doc)
    return {"id": str(doc.id), "full_name": doc.full_name, "is_active": doc.is_active}


@router.delete("/doctors/{doctor_id}")
def deactivate_doctor(
    doctor_id: UUID,
    user: CurrentUser = Depends(require_permission("doctors.manage")),
    db: Session = Depends(get_db),
):
    doc = db.get(Doctor, doctor_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Doctor not found")
    doc.is_active = False
    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="doctor.deactivate",
        entity_type="doctor",
        entity_id=str(doc.id),
    )
    db.commit()
    return {"id": str(doc.id), "is_active": False}


@router.post("/doctors/{doctor_id}/schedules", status_code=status.HTTP_201_CREATED)
def add_doctor_schedule(
    doctor_id: UUID,
    body: ScheduleCreate,
    user: CurrentUser = Depends(require_permission("doctors.manage")),
    db: Session = Depends(get_db),
):
    if db.get(Doctor, doctor_id) is None:
        raise HTTPException(status_code=404, detail="Doctor not found")
    if body.end_time <= body.start_time:
        raise HTTPException(status_code=400, detail="end_time must be after start_time")
    sched = DoctorSchedule(
        doctor_id=doctor_id,
        day_of_week=body.day_of_week,
        start_time=body.start_time,
        end_time=body.end_time,
        slot_minutes=body.slot_minutes,
    )
    db.add(sched)
    db.flush()
    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="doctor.schedule_create",
        entity_type="doctor_schedule",
        entity_id=str(sched.id),
    )
    db.commit()
    return {"id": str(sched.id), "day_of_week": sched.day_of_week}


def compute_doctor_slots(db: Session, doctor_id: UUID, date_str: str) -> list[dict]:
    """Compute available slots for a doctor on YYYY-MM-DD, excluding active bookings."""
    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="date must be YYYY-MM-DD") from exc

    doc = db.get(Doctor, doctor_id)
    if doc is None or not doc.is_active:
        raise HTTPException(status_code=404, detail="Doctor not found or inactive")

    dow = target_date.weekday()
    schedules = db.scalars(
        select(DoctorSchedule).where(
            DoctorSchedule.doctor_id == doctor_id,
            DoctorSchedule.day_of_week == dow,
        )
    ).all()

    if not schedules:
        # Default clinic window 09:00-13:00 UTC if no explicit schedule row exists
        windows = [(time(9, 0), time(13, 0), doc.consultation_minutes)]
    else:
        windows = [(s.start_time, s.end_time, s.slot_minutes) for s in schedules]

    day_start = datetime.combine(target_date, time(0, 0), tzinfo=timezone.utc)
    day_end = day_start + timedelta(days=1)
    booked_starts = {
        (dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc))
        for dt in db.scalars(
            select(Appointment.starts_at).where(
                Appointment.doctor_id == doctor_id,
                Appointment.starts_at >= day_start,
                Appointment.starts_at < day_end,
                Appointment.status.in_([AppointmentStatus.REQUESTED, AppointmentStatus.CONFIRMED]),
            )
        ).all()
    }

    slots: list[dict] = []
    for start_t, end_t, step_mins in windows:
        cursor = datetime.combine(target_date, start_t, tzinfo=timezone.utc)
        limit = datetime.combine(target_date, end_t, tzinfo=timezone.utc)
        delta = timedelta(minutes=step_mins)
        while cursor + delta <= limit:
            slots.append(
                {
                    "starts_at": cursor.isoformat(),
                    "ends_at": (cursor + delta).isoformat(),
                    "available": cursor not in booked_starts,
                }
            )
            cursor += delta
    return slots


@router.get("/doctors/{doctor_id}/slots")
def get_doctor_slots(
    doctor_id: UUID,
    date: str = Query(..., description="Target date in YYYY-MM-DD"),
    db: Session = Depends(get_db),
):
    return {"doctor_id": str(doctor_id), "date": date, "slots": compute_doctor_slots(db, doctor_id, date)}
