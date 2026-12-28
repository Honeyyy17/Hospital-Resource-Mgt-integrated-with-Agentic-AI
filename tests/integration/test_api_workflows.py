"""End-to-end API integration tests (Auth, RBAC, Booking, Resources, Agents, Approvals, Audit)."""

import sys
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "api-gateway"))

from app.config import settings  # noqa: E402
from app.db import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.security import hash_password  # noqa: E402
from database.models import (  # noqa: E402
    Base,
    Bed,
    Department,
    Doctor,
    HospitalStaff,
    OxygenInventory,
    Role,
    Ventilator,
    Ward,
)
from database.models.enums import BedStatus, OxygenItemType, OxygenStatus, VentilatorStatus, WardType  # noqa: E402
from database.seed.seed_rbac import seed_reference_data as seed_rbac  # noqa: E402


@pytest.fixture()
def client():
    settings.jwt_secret = "test-jwt-secret-key-at-least-32-chars-long"
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with TestingSession() as db:
        seed_rbac(db)
        admin_role = db.query(Role).filter(Role.name == "ADMIN").one()
        recep_role = db.query(Role).filter(Role.name == "RECEPTIONIST").one()

        db.add(
            HospitalStaff(
                email="admin@test.local",
                password_hash=hash_password("AdminPass123!"),
                full_name="Test Admin",
                role_id=admin_role.id,
            )
        )
        db.add(
            HospitalStaff(
                email="recep@test.local",
                password_hash=hash_password("RecepPass123!"),
                full_name="Test Receptionist",
                role_id=recep_role.id,
            )
        )
        dept = Department(name="Cardiology", code="CARDIOLOGY")
        db.add(dept)
        db.flush()
        doc = Doctor(department_id=dept.id, full_name="Dr. Test Heart", specialization="Cardiology")
        db.add(doc)

        ward = Ward(name="ICU-1", code="ICU-1", ward_type=WardType.ICU)
        db.add(ward)
        db.flush()
        db.add(Bed(ward_id=ward.id, bed_code="ICU-B01", bed_type="ICU", status=BedStatus.AVAILABLE))
        db.add(
            OxygenInventory(
                name="Portable Reserve",
                item_type=OxygenItemType.CYLINDER,
                capacity=40,
                available=5,
                unit="cylinders",
                status=OxygenStatus.LOW,
                location="ER",
            )
        )
        db.add(Ventilator(asset_tag="VENT-T1", model="Demo", status=VentilatorStatus.AVAILABLE, location="ICU-1"))
        db.commit()

    def override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def test_patient_auth_booking_conflict_and_pdf(client: TestClient):
    # Register patient
    reg = client.post(
        "/auth/patient/register",
        json={"email": "pat@test.local", "password": "Password123!", "full_name": "Pat One"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Patient cannot access staff directory (RBAC)
    assert client.get("/staff", headers=headers).status_code == 403

    # Discover doctor and book slot
    docs = client.get("/doctors").json()
    assert len(docs) == 1
    doc_id = docs[0]["id"]
    slot = "2026-12-15T10:00:00+00:00"

    book1 = client.post(
        "/appointments",
        headers=headers,
        json={"doctor_id": doc_id, "starts_at": slot, "reason": "Checkup", "idempotency_key": "k1"},
    )
    assert book1.status_code == 201
    booking_id = book1.json()["id"]

    # Idempotency key returns same booking
    book_idem = client.post(
        "/appointments",
        headers=headers,
        json={"doctor_id": doc_id, "starts_at": slot, "reason": "Checkup", "idempotency_key": "k1"},
    )
    assert book_idem.status_code == 201
    assert book_idem.json()["id"] == booking_id

    # Different patient / different key for same slot is rejected (409)
    book_conflict = client.post(
        "/appointments",
        headers=headers,
        json={"doctor_id": doc_id, "starts_at": slot, "reason": "Overlap", "idempotency_key": "k2"},
    )
    assert book_conflict.status_code == 409

    # PDF confirmation download
    pdf_resp = client.get(f"/appointments/{booking_id}/confirmation-pdf", headers=headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF-")

    # Level 5 booking ("accident") assigns ICU bed and creates LEVEL_5_EMERGENCY_ALERT
    l5_book = client.post(
        "/appointments",
        headers=headers,
        json={"doctor_id": doc_id, "starts_at": "2026-12-16T10:00:00+00:00", "reason": "accident with chest pain"},
    )
    assert l5_book.status_code == 201
    l5_data = l5_book.json()
    assert l5_data["risk_level"] == 5
    assert l5_data["assigned_bed"] is not None
    assert l5_data["assigned_bed"]["bed_code"] == "ICU-B01"

    # Staff can discharge the treated patient from the bed with post-treatment suggestions
    staff_login = client.post(
        "/auth/hospital/login",
        json={"email": "admin@test.local", "password": "AdminPass123!"},
    )
    staff_headers = {"Authorization": f"Bearer {staff_login.json()['access_token']}"}
    bed_id = l5_data["assigned_bed"]["bed_id"]
    dis = client.post(
        f"/resources/beds/{bed_id}/discharge",
        headers=staff_headers,
        json={"discharge_notes": "Patient treated and stable", "next_bed_status": "CLEANING"},
    )
    assert dis.status_code == 200
    assert dis.json()["bed_status"] == "CLEANING"
    assert len(dis.json()["suggestions"]) >= 3


def test_agent_run_approval_lifecycle_and_rejection_invariant(client: TestClient):
    admin_login = client.post(
        "/auth/hospital/login",
        json={"email": "admin@test.local", "password": "AdminPass123!"},
    )
    assert admin_login.status_code == 200
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    recep_login = client.post(
        "/auth/hospital/login",
        json={"email": "recep@test.local", "password": "RecepPass123!"},
    )
    recep_headers = {"Authorization": f"Bearer {recep_login.json()['access_token']}"}

    # Trigger ResourceAgent -> SafetyAgent -> ApprovalRequest
    run1 = client.post(
        "/agents/run",
        headers=admin_headers,
        json={"prompt": "Check oxygen inventory and propose refill", "context": {"auto_propose_refill": True}},
    )
    assert run1.status_code == 200
    data1 = run1.json()
    assert data1["final_status"] == "PENDING_APPROVAL"
    approval_id = data1["approval_id"]
    assert approval_id is not None

    # Receptionist cannot approve resource actions
    assert client.post(f"/agents/approvals/{approval_id}/approve", headers=recep_headers).status_code == 403

    # Admin approves -> EXECUTED
    approve_resp = client.post(f"/agents/approvals/{approval_id}/approve", headers=admin_headers)
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "EXECUTED"

    # Duplicate approval must fail (409)
    dup_resp = client.post(f"/agents/approvals/{approval_id}/approve", headers=admin_headers)
    assert dup_resp.status_code == 409

    # Second proposal -> Reject -> Cannot execute
    run2 = client.post(
        "/agents/run",
        headers=admin_headers,
        json={"prompt": "Propose oxygen refill", "context": {"proposed_action_type": "oxygen.refill", "reference": "test-ref"}},
    )
    appr2 = run2.json()["approval_id"]
    rej_resp = client.post(
        f"/agents/approvals/{appr2}/reject",
        headers=admin_headers,
        json={"reason": "Vendor delivery already in transit"},
    )
    assert rej_resp.status_code == 200
    assert rej_resp.json()["status"] == "REJECTED"

    # Rejected action can NEVER execute
    assert client.post(f"/agents/approvals/{appr2}/approve", headers=admin_headers).status_code == 409

    # Audit logs & analytics are populated
    audits = client.get("/audit-logs", headers=admin_headers)
    assert audits.status_code == 200
    assert len(audits.json()) >= 4

    overview = client.get("/analytics/overview", headers=admin_headers)
    assert overview.status_code == 200
    assert overview.json()["kpis"]["total_beds"] == 1

    # Six-agent roster, detail, intelligence, daily report, and outbox
    roster = client.get("/agents/roster", headers=admin_headers)
    assert roster.status_code == 200
    assert len(roster.json()["agents"]) == 6

    detail = client.get("/agents/ResourceBrokerAgent/detail", headers=admin_headers)
    assert detail.status_code == 200
    assert detail.json()["name"] == "ResourceBrokerAgent"

    intel = client.get("/analytics/intelligence", headers=admin_headers)
    assert intel.status_code == 200
    assert "predictive_bed_occupancy" in intel.json()

    daily = client.post("/analytics/daily-report", headers=admin_headers)
    assert daily.status_code == 200

    outbox = client.get("/analytics/outbox", headers=admin_headers)
    assert outbox.status_code == 200
    assert len(outbox.json()) >= 1

    # Auto-restock flow: create a low oxygen item and auto-restock it
    low_o2 = client.post(
        "/resources/oxygen",
        headers=admin_headers,
        json={"name": "ER Backup Tank", "item_type": "CYLINDER", "capacity": 20, "available": 2, "unit": "cylinders", "location": "ER"},
    )
    assert low_o2.status_code == 201
    restock = client.post("/resources/oxygen/auto-restock", headers=admin_headers)
    assert restock.status_code == 200
    assert restock.json()["restocked_count"] >= 1
