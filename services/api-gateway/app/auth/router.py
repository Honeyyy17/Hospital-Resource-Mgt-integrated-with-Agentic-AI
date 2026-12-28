"""Authentication & profile endpoints for patients and hospital staff."""

from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit_log import record_audit
from app.db import get_db
from app.security import (
    CurrentUser,
    create_access_token,
    generate_reset_token,
    get_current_user,
    hash_password,
    hash_reset_token,
    require_permission,
    verify_password,
)
from database.models import HospitalStaff, PasswordResetToken, Patient, Role
from database.models.enums import AccountType
from mediflow_shared.rbac import ROLE_PERMISSIONS, ROLES

router = APIRouter(prefix="/auth", tags=["auth"])


class PatientRegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=32)
    date_of_birth: date | None = None
    gender: str | None = Field(default=None, max_length=32)
    address: str | None = None


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=32)
    date_of_birth: date | None = None
    gender: str | None = Field(default=None, max_length=32)
    address: str | None = None


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)


@router.post("/patient/register", status_code=status.HTTP_201_CREATED)
def register_patient(body: PatientRegisterRequest, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    existing = db.scalar(select(Patient).where(Patient.email == email))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    mrn = f"MRN-{uuid4().hex[:8].upper()}"
    patient = Patient(
        email=email,
        password_hash=hash_password(body.password),
        full_name=body.full_name.strip(),
        phone=body.phone,
        date_of_birth=body.date_of_birth,
        gender=body.gender,
        address=body.address,
        mrn=mrn,
    )
    db.add(patient)
    db.flush()
    record_audit(
        db,
        actor_id=str(patient.id),
        actor_type="PATIENT",
        action="patient.register",
        entity_type="patient",
        entity_id=str(patient.id),
        details={"email": email},
    )
    db.commit()
    db.refresh(patient)

    token = create_access_token(
        account_id=patient.id,
        account_type="PATIENT",
        role="PATIENT",
        email=patient.email,
        full_name=patient.full_name,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "account_type": "PATIENT",
        "role": "PATIENT",
        "user": {
            "id": str(patient.id),
            "email": patient.email,
            "full_name": patient.full_name,
            "mrn": patient.mrn,
        },
    }


@router.post("/patient/login")
def login_patient(body: LoginRequest, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    patient = db.scalar(select(Patient).where(Patient.email == email))
    if patient is None or not verify_password(body.password, patient.password_hash):
        record_audit(
            db,
            actor_id=None,
            actor_type="PATIENT",
            action="auth.failed_login",
            entity_type="patient",
            details={"email": email},
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    record_audit(
        db,
        actor_id=str(patient.id),
        actor_type="PATIENT",
        action="auth.login",
        entity_type="patient",
        entity_id=str(patient.id),
    )
    db.commit()

    token = create_access_token(
        account_id=patient.id,
        account_type="PATIENT",
        role="PATIENT",
        email=patient.email,
        full_name=patient.full_name,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "account_type": "PATIENT",
        "role": "PATIENT",
        "permissions": sorted(ROLE_PERMISSIONS["PATIENT"]),
        "user": {
            "id": str(patient.id),
            "email": patient.email,
            "full_name": patient.full_name,
            "mrn": patient.mrn,
        },
    }


@router.get("/patient/me")
def patient_me(user: CurrentUser = Depends(require_permission("profile.read_self")), db: Session = Depends(get_db)):
    patient = db.get(Patient, user.account_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found")
    return {
        "id": str(patient.id),
        "email": patient.email,
        "full_name": patient.full_name,
        "phone": patient.phone,
        "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
        "gender": patient.gender,
        "address": patient.address,
        "mrn": patient.mrn,
        "role": "PATIENT",
        "permissions": sorted(user.permissions),
    }


@router.put("/patient/profile")
def update_patient_profile(
    body: ProfileUpdateRequest,
    user: CurrentUser = Depends(require_permission("profile.update_self")),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, user.account_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found")
    for field in ("full_name", "phone", "date_of_birth", "gender", "address"):
        val = getattr(body, field)
        if val is not None:
            setattr(patient, field, val)
    record_audit(
        db,
        actor_id=str(patient.id),
        actor_type="PATIENT",
        action="patient.profile_update",
        entity_type="patient",
        entity_id=str(patient.id),
    )
    db.commit()
    db.refresh(patient)
    return {
        "id": str(patient.id),
        "email": patient.email,
        "full_name": patient.full_name,
        "phone": patient.phone,
        "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
        "gender": patient.gender,
        "address": patient.address,
        "mrn": patient.mrn,
    }


@router.post("/patient/forgot-password")
def forgot_password(body: ForgotPasswordRequest, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    patient = db.scalar(select(Patient).where(Patient.email == email))
    if patient is None:
        # Return generic success so account existence is not leaked.
        return {"status": "ok", "message": "If that account exists, a reset token was generated."}

    raw_token = generate_reset_token()
    reset_row = PasswordResetToken(
        account_type=AccountType.PATIENT,
        account_id=patient.id,
        token_hash=hash_reset_token(raw_token),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
    )
    db.add(reset_row)
    record_audit(
        db,
        actor_id=str(patient.id),
        actor_type="PATIENT",
        action="patient.forgot_password",
        entity_type="patient",
        entity_id=str(patient.id),
    )
    db.commit()
    return {
        "status": "ok",
        "message": "Password reset token issued (valid for 30 minutes).",
        "reset_token_preview": raw_token,
    }


@router.post("/patient/reset-password")
def reset_password(body: ResetPasswordRequest, db: Session = Depends(get_db)):
    token_hash = hash_reset_token(body.token)
    row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))
    now = datetime.now(timezone.utc)
    if row is None or row.used_at is not None:
        raise HTTPException(status_code=400, detail="Invalid or already used reset token")

    expires = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=timezone.utc)
    if expires < now:
        raise HTTPException(status_code=400, detail="Reset token has expired")

    patient = db.get(Patient, row.account_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Account not found")

    patient.password_hash = hash_password(body.new_password)
    row.used_at = now
    record_audit(
        db,
        actor_id=str(patient.id),
        actor_type="PATIENT",
        action="patient.reset_password",
        entity_type="patient",
        entity_id=str(patient.id),
    )
    db.commit()
    return {"status": "ok", "message": "Password updated successfully"}


@router.post("/hospital/login")
def login_hospital_staff(body: LoginRequest, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    staff = db.scalar(select(HospitalStaff).where(HospitalStaff.email == email))
    if staff is None or not staff.is_active or not verify_password(body.password, staff.password_hash):
        record_audit(
            db,
            actor_id=None,
            actor_type="STAFF",
            action="auth.failed_login",
            entity_type="hospital_staff",
            details={"email": email},
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    role_row = db.get(Role, staff.role_id)
    if role_row is None:
        raise HTTPException(status_code=500, detail="Staff role missing")

    record_audit(
        db,
        actor_id=str(staff.id),
        actor_type="STAFF",
        action="auth.login",
        entity_type="hospital_staff",
        entity_id=str(staff.id),
        details={"role": role_row.name},
    )
    db.commit()

    token = create_access_token(
        account_id=staff.id,
        account_type="STAFF",
        role=role_row.name,
        email=staff.email,
        full_name=staff.full_name,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "account_type": "STAFF",
        "role": role_row.name,
        "permissions": sorted(ROLE_PERMISSIONS[role_row.name]),
        "user": {
            "id": str(staff.id),
            "email": staff.email,
            "full_name": staff.full_name,
            "role": role_row.name,
        },
    }


@router.get("/hospital/me")
def hospital_me(user: CurrentUser = Depends(get_current_user)):
    if user.account_type != "STAFF":
        raise HTTPException(status_code=403, detail="Hospital staff account required")
    return {
        "id": str(user.account_id),
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "permissions": sorted(user.permissions),
    }


@router.get("/hospital/roles")
def hospital_roles(_user: CurrentUser = Depends(get_current_user)):
    return {
        "roles": [
            {"name": role, "permissions": sorted(ROLE_PERMISSIONS[role])}
            for role in ROLES
        ]
    }
