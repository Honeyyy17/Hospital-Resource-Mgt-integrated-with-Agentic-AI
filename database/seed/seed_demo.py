"""Development demonstration seed script.

Marks all seeded operational rows with DataOrigin.SIMULATED.
Refuses to run without DATABASE_URL and never embeds a public default admin password.
"""

from datetime import time
import os
import secrets
import sys
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "packages" / "shared"))
sys.path.insert(0, str(ROOT / "services" / "api-gateway"))

from app.security import hash_password  # noqa: E402
from database.models import (  # noqa: E402
    Bed,
    Department,
    Doctor,
    DoctorSchedule,
    HospitalStaff,
    OxygenInventory,
    Patient,
    Role,
    Ventilator,
    Ward,
)
from database.models.enums import (  # noqa: E402
    BedStatus,
    DataOrigin,
    OxygenItemType,
    OxygenStatus,
    VentilatorStatus,
    WardType,
)
from database.seed.seed_rbac import seed_reference_data as seed_rbac  # noqa: E402


def main() -> None:
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        raise SystemExit("DATABASE_URL must be set before running seed_demo.py")

    engine = create_engine(db_url)
    with Session(engine) as db:
        seed_rbac(db)

        # Departments
        dept_defs = [
            ("CARDIOLOGY", "Cardiology", "Heart and vascular outpatient and inpatient care."),
            ("PULMONOLOGY", "Pulmonology", "Respiratory and ventilator care."),
            ("NEUROLOGY", "Neurology", "Brain and nervous system care."),
            ("GENERAL_MEDICINE", "General Medicine", "Primary adult outpatient consultations."),
            ("PEDIATRICS", "Pediatrics", "Infant and child care."),
        ]
        depts: dict[str, Department] = {}
        for code, name, desc in dept_defs:
            existing = db.scalar(select(Department).where(Department.code == code))
            if existing is None:
                existing = Department(code=code, name=name, description=desc)
                db.add(existing)
                db.flush()
            depts[code] = existing

        # Doctors
        doc_defs = [
            ("Dr. Priya Sharma", "Interventional Cardiology", "CARDIOLOGY"),
            ("Dr. Marcus Vance", "Pulmonary & Critical Care", "PULMONOLOGY"),
            ("Dr. Elena Rostova", "Clinical Neurology", "NEUROLOGY"),
            ("Dr. Samuel Okafor", "Internal Medicine", "GENERAL_MEDICINE"),
            ("Dr. Hannah Lin", "General Pediatrics", "PEDIATRICS"),
        ]
        for full_name, spec, dept_code in doc_defs:
            existing_doc = db.scalar(select(Doctor).where(Doctor.full_name == full_name))
            if existing_doc is None:
                doc = Doctor(
                    department_id=depts[dept_code].id,
                    full_name=full_name,
                    specialization=spec,
                    biography=f"Senior specialist in {spec} (demonstration profile).",
                    consultation_minutes=20,
                    origin=DataOrigin.SIMULATED,
                )
                db.add(doc)
                db.flush()
                for dow in range(0, 5):
                    db.add(
                        DoctorSchedule(
                            doctor_id=doc.id,
                            day_of_week=dow,
                            start_time=time(9, 0),
                            end_time=time(13, 0),
                            slot_minutes=20,
                        )
                    )

        # Wards & Beds
        ward_defs = [
            ("WARD-GEN-A", "General Ward A", WardType.GENERAL, "Floor 2", 6),
            ("WARD-ICU-1", "Intensive Care Unit 1", WardType.ICU, "Floor 3", 4),
            ("WARD-CCU-1", "Cardiac Care Unit", WardType.CCU, "Floor 3", 4),
        ]
        for wcode, wname, wtype, floor, count in ward_defs:
            ward = db.scalar(select(Ward).where(Ward.code == wcode))
            if ward is None:
                ward = Ward(code=wcode, name=wname, ward_type=wtype, floor=floor)
                db.add(ward)
                db.flush()
            for idx in range(1, count + 1):
                bcode = f"{wcode}-B{idx:02d}"
                if db.scalar(select(Bed).where(Bed.ward_id == ward.id, Bed.bed_code == bcode)) is None:
                    status = BedStatus.OCCUPIED if idx == 1 else BedStatus.AVAILABLE
                    db.add(
                        Bed(
                            ward_id=ward.id,
                            bed_code=bcode,
                            bed_type=wtype.value,
                            status=status,
                            origin=DataOrigin.SIMULATED,
                        )
                    )

        # Oxygen Inventory
        o2_defs = [
            ("Main Liquid Oxygen Bulk Tank", OxygenItemType.BULK_TANK, 5000, 3800, "L", OxygenStatus.IN_SERVICE, "Plant Yard"),
            ("ICU Manifold Bank A", OxygenItemType.MANIFOLD, 20, 16, "cylinders", OxygenStatus.IN_SERVICE, "Floor 3 Manifold"),
            ("Portable D-Cylinder Reserve", OxygenItemType.CYLINDER, 40, 8, "cylinders", OxygenStatus.LOW, "ER Store"),
        ]
        for name, itype, cap, avail, unit, status, loc in o2_defs:
            if db.scalar(select(OxygenInventory).where(OxygenInventory.name == name)) is None:
                db.add(
                    OxygenInventory(
                        name=name,
                        item_type=itype,
                        capacity=cap,
                        available=avail,
                        unit=unit,
                        status=status,
                        location=loc,
                        origin=DataOrigin.SIMULATED,
                    )
                )

        # Ventilators
        for idx in range(1, 7):
            tag = f"VENT-{idx:03d}"
            if db.scalar(select(Ventilator).where(Ventilator.asset_tag == tag)) is None:
                vstatus = VentilatorStatus.IN_USE if idx <= 2 else (VentilatorStatus.MAINTENANCE if idx == 6 else VentilatorStatus.AVAILABLE)
                db.add(
                    Ventilator(
                        asset_tag=tag,
                        model="Puritan Bennett 980 (Demo)",
                        status=vstatus,
                        location="ICU-1" if idx <= 4 else "Biomed Workshop",
                        origin=DataOrigin.SIMULATED,
                    )
                )

        # Optional local dev admin/patient from env or generated secret
        dev_staff_pw = os.environ.get("DEV_STAFF_PASSWORD") or secrets.token_urlsafe(12)
        admin_role = db.scalar(select(Role).where(Role.name == "ADMIN"))
        if admin_role and db.scalar(select(HospitalStaff).where(HospitalStaff.email == "admin@mediflow.local")) is None:
            db.add(
                HospitalStaff(
                    email="admin@mediflow.local",
                    password_hash=hash_password(dev_staff_pw),
                    full_name="Local Demo Admin",
                    role_id=admin_role.id,
                    origin=DataOrigin.SIMULATED,
                )
            )
            print(f"Created local dev staff admin@mediflow.local (password: {dev_staff_pw})")

        if db.scalar(select(Patient).where(Patient.email == "patient@mediflow.local")) is None:
            dev_pat_pw = os.environ.get("DEV_PATIENT_PASSWORD") or secrets.token_urlsafe(12)
            db.add(
                Patient(
                    email="patient@mediflow.local",
                    password_hash=hash_password(dev_pat_pw),
                    full_name="Demo Patient",
                    mrn="MRN-DEMO001",
                    origin=DataOrigin.SIMULATED,
                )
            )
            print(f"Created local dev patient patient@mediflow.local (password: {dev_pat_pw})")

        db.commit()
    print("Demo seed complete.")


if __name__ == "__main__":
    main()
