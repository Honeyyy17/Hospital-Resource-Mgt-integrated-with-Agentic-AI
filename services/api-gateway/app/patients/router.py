"""Patient directory and hospital staff management endpoints."""

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit_log import record_audit
from app.db import get_db
from app.security import CurrentUser, hash_password, require_permission
from database.models import Admission, Department, HospitalStaff, Patient, Role

router = APIRouter(tags=["patients-and-staff"])


class StaffCreate(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    role_name: str = Field(min_length=2, max_length=64)
    department_id: UUID | None = None


@router.get("/patients")
def list_patients(
    search: str | None = None,
    _user: CurrentUser = Depends(require_permission("patients.read")),
    db: Session = Depends(get_db),
):
    stmt = select(Patient).order_by(Patient.created_at.desc()).limit(100)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            (Patient.full_name.ilike(term))
            | (Patient.email.ilike(term))
            | (Patient.mrn.ilike(term))
        )
    rows = db.scalars(stmt).all()
    return [
        {
            "id": str(p.id),
            "email": p.email,
            "full_name": p.full_name,
            "phone": p.phone,
            "mrn": p.mrn,
            "gender": p.gender,
            "date_of_birth": p.date_of_birth.isoformat() if p.date_of_birth else None,
            "origin": p.origin.value,
            "created_at": p.created_at.isoformat(),
        }
        for p in rows
    ]


@router.get("/patients/{patient_id}")
def get_patient(
    patient_id: UUID,
    _user: CurrentUser = Depends(require_permission("patients.read")),
    db: Session = Depends(get_db),
):
    p = db.get(Patient, patient_id)
    if p is None:
        raise HTTPException(status_code=404, detail="Patient not found")
    admissions = db.scalars(
        select(Admission).where(Admission.patient_id == patient_id).order_by(Admission.admitted_at.desc())
    ).all()
    return {
        "id": str(p.id),
        "email": p.email,
        "full_name": p.full_name,
        "phone": p.phone,
        "mrn": p.mrn,
        "gender": p.gender,
        "address": p.address,
        "date_of_birth": p.date_of_birth.isoformat() if p.date_of_birth else None,
        "admissions": [
            {
                "id": str(a.id),
                "bed_id": str(a.bed_id),
                "status": a.status.value,
                "admitted_at": a.admitted_at.isoformat(),
                "discharged_at": a.discharged_at.isoformat() if a.discharged_at else None,
            }
            for a in admissions
        ],
    }


@router.get("/staff")
def list_staff(
    _user: CurrentUser = Depends(require_permission("staff.manage")),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(HospitalStaff).order_by(HospitalStaff.full_name)).all()
    roles = {r.id: r.name for r in db.scalars(select(Role)).all()}
    depts = {d.id: d.name for d in db.scalars(select(Department)).all()}
    return [
        {
            "id": str(s.id),
            "email": s.email,
            "full_name": s.full_name,
            "role": roles.get(s.role_id, ""),
            "department_id": str(s.department_id) if s.department_id else None,
            "department_name": depts.get(s.department_id, "") if s.department_id else "",
            "is_active": s.is_active,
            "origin": s.origin.value,
        }
        for s in rows
    ]


@router.post("/staff", status_code=status.HTTP_201_CREATED)
def create_staff(
    body: StaffCreate,
    user: CurrentUser = Depends(require_permission("staff.manage")),
    db: Session = Depends(get_db),
):
    email = body.email.strip().lower()
    if db.scalar(select(HospitalStaff).where(HospitalStaff.email == email)) is not None:
        raise HTTPException(status_code=409, detail="Staff email already exists")

    role_row = db.scalar(select(Role).where(Role.name == body.role_name.strip().upper()))
    if role_row is None:
        raise HTTPException(status_code=400, detail=f"Unknown role: {body.role_name}")

    staff = HospitalStaff(
        email=email,
        password_hash=hash_password(body.password),
        full_name=body.full_name.strip(),
        role_id=role_row.id,
        department_id=body.department_id,
    )
    db.add(staff)
    db.flush()
    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="staff.create",
        entity_type="hospital_staff",
        entity_id=str(staff.id),
        details={"role": role_row.name, "email": email},
    )
    db.commit()
    return {"id": str(staff.id), "email": staff.email, "role": role_row.name}
