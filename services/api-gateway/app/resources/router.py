"""Hospital resources endpoints: wards, beds, oxygen inventory, and ventilators."""

from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit_log import record_audit
from app.bus import event_bus
from app.db import get_db
from app.redis_lock import is_duplicate_alert
from app.security import CurrentUser, require_permission
from database.models import (
    Admission,
    Bed,
    Notification,
    OxygenInventory,
    OxygenTransaction,
    Patient,
    Ventilator,
    VentilatorMaintenance,
    Ward,
)
from database.models.enums import (
    AdmissionStatus,
    BedStatus,
    OxygenItemType,
    OxygenStatus,
    VentilatorStatus,
)

router = APIRouter(prefix="/resources", tags=["resources"])


class BedAssignRequest(BaseModel):
    patient_id: UUID


class BedStatusRequest(BaseModel):
    status: BedStatus


class BedDischargeRequest(BaseModel):
    discharge_notes: str = Field(default="Patient treated and stabilized.", max_length=1000)
    next_bed_status: BedStatus = BedStatus.CLEANING


class BedTransferRequest(BaseModel):
    patient_id: UUID
    from_bed_id: UUID
    to_bed_id: UUID


class OxygenCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    item_type: OxygenItemType
    capacity: Decimal = Field(gt=0)
    available: Decimal = Field(ge=0)
    unit: str = Field(default="units", max_length=16)
    location: str = Field(default="", max_length=120)


class OxygenRefillRequest(BaseModel):
    quantity_delta: Decimal
    reason: str = Field(min_length=2, max_length=200)


class VentilatorCreateRequest(BaseModel):
    asset_tag: str = Field(min_length=2, max_length=64)
    model: str = Field(default="", max_length=120)
    location: str = Field(default="", max_length=120)


class VentilatorStatusRequest(BaseModel):
    status: VentilatorStatus
    location: str | None = None
    maintenance_notes: str | None = None


@router.get("/beds")
def list_beds(
    ward_type: str | None = None,
    status_filter: str | None = None,
    _user: CurrentUser = Depends(require_permission("beds.read")),
    db: Session = Depends(get_db),
):
    wards = {w.id: w for w in db.scalars(select(Ward)).all()}
    beds = db.scalars(select(Bed).order_by(Bed.bed_code)).all()
    active_admissions = {
        a.bed_id: a
        for a in db.scalars(select(Admission).where(Admission.status == AdmissionStatus.ADMITTED)).all()
    }
    patients = {p.id: p for p in db.scalars(select(Patient)).all()}

    result = []
    for b in beds:
        ward = wards.get(b.ward_id)
        if ward_type and ward and ward.ward_type.value != ward_type.upper():
            continue
        if status_filter and b.status.value != status_filter.upper():
            continue
        adm = active_admissions.get(b.id)
        pat = patients.get(adm.patient_id) if adm else None
        result.append(
            {
                "id": str(b.id),
                "bed_code": b.bed_code,
                "bed_type": b.bed_type,
                "status": b.status.value,
                "ward_id": str(b.ward_id),
                "ward_name": ward.name if ward else "",
                "ward_type": ward.ward_type.value if ward else "",
                "patient_id": str(pat.id) if pat else None,
                "patient_name": pat.full_name if pat else None,
                "origin": b.origin.value,
            }
        )
    return result


@router.get("/beds/stats")
def bed_stats(
    _user: CurrentUser = Depends(require_permission("beds.read")),
    db: Session = Depends(get_db),
):
    wards = {w.id: w for w in db.scalars(select(Ward)).all()}
    beds = db.scalars(select(Bed)).all()
    total = len(beds)
    by_status: dict[str, int] = {s.value: 0 for s in BedStatus}
    by_ward: dict[str, dict[str, int]] = {}
    for b in beds:
        by_status[b.status.value] = by_status.get(b.status.value, 0) + 1
        w = wards.get(b.ward_id)
        wname = w.name if w else "Unknown"
        if wname not in by_ward:
            by_ward[wname] = {"total": 0, "occupied": 0, "available": 0, "ward_type": w.ward_type.value if w else ""}
        by_ward[wname]["total"] += 1
        if b.status == BedStatus.OCCUPIED:
            by_ward[wname]["occupied"] += 1
        elif b.status == BedStatus.AVAILABLE:
            by_ward[wname]["available"] += 1

    icu_beds = [b for b in beds if wards.get(b.ward_id) and wards[b.ward_id].ward_type.value == "ICU"]
    icu_occupied = sum(1 for b in icu_beds if b.status == BedStatus.OCCUPIED)
    return {
        "total_beds": total,
        "available_beds": by_status["AVAILABLE"],
        "occupied_beds": by_status["OCCUPIED"],
        "by_status": by_status,
        "icu_total": len(icu_beds),
        "icu_occupied": icu_occupied,
        "by_ward": by_ward,
    }


@router.post("/beds/{bed_id}/assign")
def assign_bed(
    bed_id: UUID,
    body: BedAssignRequest,
    user: CurrentUser = Depends(require_permission("beds.assign")),
    db: Session = Depends(get_db),
):
    bed = db.get(Bed, bed_id)
    if bed is None:
        raise HTTPException(status_code=404, detail="Bed not found")
    if bed.status not in (BedStatus.AVAILABLE, BedStatus.RESERVED):
        raise HTTPException(status_code=409, detail=f"Bed is {bed.status.value}, cannot assign")

    patient = db.get(Patient, body.patient_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found")

    bed.status = BedStatus.OCCUPIED
    adm = Admission(
        patient_id=patient.id,
        bed_id=bed.id,
        status=AdmissionStatus.ADMITTED,
        admitted_at=datetime.now(timezone.utc),
    )
    db.add(adm)
    db.flush()
    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="bed.assign",
        entity_type="bed",
        entity_id=str(bed.id),
        details={"patient_id": str(patient.id), "admission_id": str(adm.id)},
    )
    db.commit()

    event_bus.publish(
        topic="bed.updated",
        aggregate_id=str(bed.id),
        actor_id=str(user.account_id),
        payload={"bed_id": str(bed.id), "bed_code": bed.bed_code, "status": bed.status.value},
    )
    return {"bed_id": str(bed.id), "status": bed.status.value, "admission_id": str(adm.id)}


@router.post("/beds/{bed_id}/status")
def update_bed_status(
    bed_id: UUID,
    body: BedStatusRequest,
    user: CurrentUser = Depends(require_permission("beds.update_status")),
    db: Session = Depends(get_db),
):
    bed = db.get(Bed, bed_id)
    if bed is None:
        raise HTTPException(status_code=404, detail="Bed not found")
    if body.status == BedStatus.AVAILABLE:
        active = db.scalars(
            select(Admission).where(Admission.bed_id == bed.id, Admission.status == AdmissionStatus.ADMITTED)
        ).all()
        for adm in active:
            adm.status = AdmissionStatus.DISCHARGED
            adm.discharged_at = datetime.now(timezone.utc)
    bed.status = body.status
    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="bed.status_update",
        entity_type="bed",
        entity_id=str(bed.id),
        details={"status": body.status.value},
    )
    db.commit()
    event_bus.publish(
        topic="bed.updated",
        aggregate_id=str(bed.id),
        actor_id=str(user.account_id),
        payload={"bed_id": str(bed.id), "bed_code": bed.bed_code, "status": bed.status.value},
    )
    return {"bed_id": str(bed.id), "status": bed.status.value}


@router.post("/beds/{bed_id}/discharge")
def discharge_patient_from_bed(
    bed_id: UUID,
    body: BedDischargeRequest,
    user: CurrentUser = Depends(require_permission("beds.update_status")),
    db: Session = Depends(get_db),
):
    bed = db.get(Bed, bed_id)
    if bed is None:
        raise HTTPException(status_code=404, detail="Bed not found")

    active_adm = db.scalar(
        select(Admission).where(Admission.bed_id == bed.id, Admission.status == AdmissionStatus.ADMITTED)
    )
    if active_adm is None:
        raise HTTPException(status_code=409, detail="No admitted patient currently assigned to this bed")

    now = datetime.now(timezone.utc)
    active_adm.status = AdmissionStatus.DISCHARGED
    active_adm.discharged_at = now
    bed.status = body.next_bed_status

    patient = db.get(Patient, active_adm.patient_id)
    ward = db.get(Ward, bed.ward_id)

    suggestions = [
        "Schedule an outpatient follow-up consultation within 7 days via the Patient Portal.",
        "Review prescribed discharge instructions, rest schedule, and hydration guidance with the attending clinician.",
        "Monitor for any return of red-flag symptoms (chest pain, shortness of breath, persistent fever) and seek immediate care if they occur.",
        f"Housekeeping: prepare bed {bed.bed_code} ({ward.name if ward else 'Ward'}) — status set to {bed.status.value}.",
    ]

    if patient is not None:
        db.add(
            Notification(
                recipient_type="PATIENT",
                recipient_id=patient.id,
                title=f"Discharge Summary & Care Suggestions ({bed.bed_code})",
                body=f"{body.discharge_notes} Next steps: {suggestions[0]}",
                category="DISCHARGE",
            )
        )

    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="bed.discharge",
        entity_type="bed",
        entity_id=str(bed.id),
        details={
            "admission_id": str(active_adm.id),
            "patient_id": str(active_adm.patient_id),
            "notes": body.discharge_notes,
            "next_bed_status": bed.status.value,
        },
    )
    db.commit()

    event_bus.publish(
        topic="bed.updated",
        aggregate_id=str(bed.id),
        actor_id=str(user.account_id),
        payload={"bed_id": str(bed.id), "bed_code": bed.bed_code, "status": bed.status.value, "discharged": True},
    )

    return {
        "bed_id": str(bed.id),
        "bed_code": bed.bed_code,
        "bed_status": bed.status.value,
        "admission_id": str(active_adm.id),
        "patient_name": patient.full_name if patient else "",
        "discharged_at": now.isoformat(),
        "discharge_notes": body.discharge_notes,
        "suggestions": suggestions,
    }


@router.post("/beds/transfer")
def transfer_bed(
    body: BedTransferRequest,
    user: CurrentUser = Depends(require_permission("beds.assign")),
    db: Session = Depends(get_db),
):
    from_bed = db.get(Bed, body.from_bed_id)
    to_bed = db.get(Bed, body.to_bed_id)
    if from_bed is None or to_bed is None:
        raise HTTPException(status_code=404, detail="Bed not found")
    if to_bed.status != BedStatus.AVAILABLE:
        raise HTTPException(status_code=409, detail="Target bed is not available")

    active = db.scalar(
        select(Admission).where(
            Admission.bed_id == from_bed.id,
            Admission.patient_id == body.patient_id,
            Admission.status == AdmissionStatus.ADMITTED,
        )
    )
    if active is None:
        raise HTTPException(status_code=404, detail="Active admission not found on source bed")

    now = datetime.now(timezone.utc)
    active.status = AdmissionStatus.TRANSFERRED
    active.discharged_at = now
    from_bed.status = BedStatus.CLEANING

    to_bed.status = BedStatus.OCCUPIED
    new_adm = Admission(
        patient_id=body.patient_id,
        bed_id=to_bed.id,
        status=AdmissionStatus.ADMITTED,
        admitted_at=now,
    )
    db.add(new_adm)
    db.flush()
    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="bed.transfer",
        entity_type="bed",
        entity_id=str(to_bed.id),
        details={"from_bed_id": str(from_bed.id), "to_bed_id": str(to_bed.id)},
    )
    db.commit()
    return {"from_bed_id": str(from_bed.id), "to_bed_id": str(to_bed.id), "new_admission_id": str(new_adm.id)}


@router.get("/oxygen")
def list_oxygen(
    _user: CurrentUser = Depends(require_permission("oxygen.read")),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(OxygenInventory).order_by(OxygenInventory.name)).all()
    txns = db.scalars(select(OxygenTransaction).order_by(OxygenTransaction.created_at.desc()).limit(25)).all()
    return {
        "items": [
            {
                "id": str(r.id),
                "name": r.name,
                "item_type": r.item_type.value,
                "capacity": float(r.capacity),
                "available": float(r.available),
                "unit": r.unit,
                "status": r.status.value,
                "location": r.location,
                "origin": r.origin.value,
            }
            for r in rows
        ],
        "transactions": [
            {
                "id": str(t.id),
                "inventory_id": str(t.inventory_id),
                "quantity_delta": float(t.quantity_delta),
                "balance_after": float(t.balance_after),
                "reason": t.reason,
                "created_at": t.created_at.isoformat(),
            }
            for t in txns
        ],
    }


@router.post("/oxygen", status_code=status.HTTP_201_CREATED)
def create_oxygen_item(
    body: OxygenCreateRequest,
    user: CurrentUser = Depends(require_permission("oxygen.manage")),
    db: Session = Depends(get_db),
):
    ratio = body.available / body.capacity if body.capacity > 0 else Decimal(0)
    o2_status = OxygenStatus.EMPTY if body.available == 0 else (OxygenStatus.LOW if ratio < Decimal("0.25") else OxygenStatus.IN_SERVICE)
    item = OxygenInventory(
        name=body.name.strip(),
        item_type=body.item_type,
        capacity=body.capacity,
        available=body.available,
        unit=body.unit,
        status=o2_status,
        location=body.location,
    )
    db.add(item)
    db.flush()
    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="oxygen.create",
        entity_type="oxygen_inventory",
        entity_id=str(item.id),
    )
    db.commit()
    return {"id": str(item.id), "name": item.name, "status": item.status.value}


@router.post("/oxygen/{item_id}/transaction")
def update_oxygen_stock(
    item_id: UUID,
    body: OxygenRefillRequest,
    user: CurrentUser = Depends(require_permission("oxygen.manage")),
    db: Session = Depends(get_db),
):
    item = db.get(OxygenInventory, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Oxygen inventory item not found")
    new_available = item.available + body.quantity_delta
    if new_available < 0 or new_available > item.capacity:
        raise HTTPException(status_code=400, detail="Resulting stock must be between 0 and capacity")

    item.available = new_available
    ratio = item.available / item.capacity if item.capacity > 0 else Decimal(0)
    if item.available == 0:
        item.status = OxygenStatus.EMPTY
    elif ratio < Decimal("0.25"):
        item.status = OxygenStatus.LOW
    else:
        item.status = OxygenStatus.IN_SERVICE

    txn = OxygenTransaction(
        inventory_id=item.id,
        quantity_delta=body.quantity_delta,
        balance_after=item.available,
        reason=body.reason.strip(),
        actor_id=user.account_id,
    )
    db.add(txn)
    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="oxygen.transaction",
        entity_type="oxygen_inventory",
        entity_id=str(item.id),
        details={"delta": float(body.quantity_delta), "balance_after": float(item.available)},
    )
    db.commit()

    event_bus.publish(
        topic="oxygen.updated",
        aggregate_id=str(item.id),
        actor_id=str(user.account_id),
        payload={"item_id": str(item.id), "available": float(item.available), "status": item.status.value},
    )
    if item.status in (OxygenStatus.LOW, OxygenStatus.EMPTY) and not is_duplicate_alert(f"oxygen:{item.id}:{item.status.value}"):
        event_bus.publish(
            topic="resource.alert",
            aggregate_id=str(item.id),
            actor_id=str(user.account_id),
            payload={"resource": "oxygen", "item_id": str(item.id), "name": item.name, "status": item.status.value},
        )
    return {"id": str(item.id), "available": float(item.available), "status": item.status.value}


@router.post("/oxygen/auto-restock")
def auto_restock_oxygen(
    user: CurrentUser = Depends(require_permission("oxygen.manage")),
    db: Session = Depends(get_db),
):
    low_items = db.scalars(
        select(OxygenInventory).where(OxygenInventory.status.in_([OxygenStatus.LOW, OxygenStatus.EMPTY]))
    ).all()
    restocked = []
    for item in low_items:
        delta = item.capacity - item.available
        if delta <= 0:
            continue
        item.available = item.capacity
        item.status = OxygenStatus.IN_SERVICE
        db.add(
            OxygenTransaction(
                inventory_id=item.id,
                quantity_delta=delta,
                balance_after=item.available,
                reason="Automated low-stock restock",
                actor_id=user.account_id,
            )
        )
        record_audit(
            db,
            actor_id=str(user.account_id),
            actor_type="STAFF",
            action="oxygen.auto_restock",
            entity_type="oxygen_inventory",
            entity_id=str(item.id),
            details={"delta": float(delta), "balance_after": float(item.available)},
        )
        restocked.append({"id": str(item.id), "name": item.name, "added": float(delta), "available": float(item.available)})
    db.commit()
    return {"restocked_count": len(restocked), "items": restocked}


@router.get("/ventilators")
def list_ventilators(
    _user: CurrentUser = Depends(require_permission("ventilators.read")),
    db: Session = Depends(get_db),
):
    vents = db.scalars(select(Ventilator).order_by(Ventilator.asset_tag)).all()
    maint = db.scalars(select(VentilatorMaintenance).order_by(VentilatorMaintenance.started_at.desc()).limit(25)).all()
    return {
        "items": [
            {
                "id": str(v.id),
                "asset_tag": v.asset_tag,
                "model": v.model,
                "status": v.status.value,
                "location": v.location,
                "origin": v.origin.value,
            }
            for v in vents
        ],
        "maintenance": [
            {
                "id": str(m.id),
                "ventilator_id": str(m.ventilator_id),
                "notes": m.notes,
                "started_at": m.started_at.isoformat(),
                "completed_at": m.completed_at.isoformat() if m.completed_at else None,
            }
            for m in maint
        ],
    }


@router.post("/ventilators", status_code=status.HTTP_201_CREATED)
def create_ventilator(
    body: VentilatorCreateRequest,
    user: CurrentUser = Depends(require_permission("ventilators.manage")),
    db: Session = Depends(get_db),
):
    vent = Ventilator(
        asset_tag=body.asset_tag.strip().upper(),
        model=body.model.strip(),
        status=VentilatorStatus.AVAILABLE,
        location=body.location.strip(),
    )
    db.add(vent)
    db.flush()
    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="ventilator.create",
        entity_type="ventilator",
        entity_id=str(vent.id),
    )
    db.commit()
    return {"id": str(vent.id), "asset_tag": vent.asset_tag, "status": vent.status.value}


@router.post("/ventilators/{vent_id}/status")
def update_ventilator_status(
    vent_id: UUID,
    body: VentilatorStatusRequest,
    user: CurrentUser = Depends(require_permission("ventilators.manage")),
    db: Session = Depends(get_db),
):
    vent = db.get(Ventilator, vent_id)
    if vent is None:
        raise HTTPException(status_code=404, detail="Ventilator not found")
    vent.status = body.status
    if body.location is not None:
        vent.location = body.location
    if body.status == VentilatorStatus.MAINTENANCE:
        db.add(
            VentilatorMaintenance(
                ventilator_id=vent.id,
                notes=body.maintenance_notes or "Scheduled maintenance",
                started_at=datetime.now(timezone.utc),
                performed_by=user.account_id,
            )
        )
    record_audit(
        db,
        actor_id=str(user.account_id),
        actor_type="STAFF",
        action="ventilator.status_update",
        entity_type="ventilator",
        entity_id=str(vent.id),
        details={"status": body.status.value},
    )
    db.commit()
    event_bus.publish(
        topic="ventilator.updated",
        aggregate_id=str(vent.id),
        actor_id=str(user.account_id),
        payload={"ventilator_id": str(vent.id), "asset_tag": vent.asset_tag, "status": vent.status.value},
    )
    return {"id": str(vent.id), "status": vent.status.value}
