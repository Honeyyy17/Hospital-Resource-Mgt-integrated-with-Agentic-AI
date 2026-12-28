import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from database.models.base import Base, created_at, updated_at, uuid_pk
from database.models.enums import (
    AdmissionStatus,
    BedStatus,
    DataOrigin,
    OxygenItemType,
    OxygenStatus,
    VentilatorStatus,
    WardType,
)


def _enum(kind: type) -> Enum:
    return Enum(kind, native_enum=False, length=32)


class Ward(Base):
    __tablename__ = "wards"

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    ward_type: Mapped[WardType] = mapped_column(_enum(WardType), nullable=False)
    floor: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class Bed(Base):
    __tablename__ = "beds"
    __table_args__ = (UniqueConstraint("ward_id", "bed_code", name="uq_ward_bed_code"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    ward_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("wards.id"), nullable=False, index=True
    )
    bed_code: Mapped[str] = mapped_column(String(32), nullable=False)
    bed_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[BedStatus] = mapped_column(
        _enum(BedStatus), default=BedStatus.AVAILABLE, nullable=False, index=True
    )
    origin: Mapped[DataOrigin] = mapped_column(_enum(DataOrigin), default=DataOrigin.LIVE, nullable=False)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class Admission(Base):
    __tablename__ = "admissions"

    id: Mapped[uuid.UUID] = uuid_pk()
    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("patients.id"), nullable=False, index=True
    )
    bed_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("beds.id"), nullable=False, index=True
    )
    status: Mapped[AdmissionStatus] = mapped_column(
        _enum(AdmissionStatus), default=AdmissionStatus.ADMITTED, nullable=False
    )
    admitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    discharged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    origin: Mapped[DataOrigin] = mapped_column(_enum(DataOrigin), default=DataOrigin.LIVE, nullable=False)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class OxygenInventory(Base):
    __tablename__ = "oxygen_inventory"

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    item_type: Mapped[OxygenItemType] = mapped_column(_enum(OxygenItemType), nullable=False)
    capacity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    available: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[OxygenStatus] = mapped_column(_enum(OxygenStatus), nullable=False)
    location: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    origin: Mapped[DataOrigin] = mapped_column(_enum(DataOrigin), default=DataOrigin.LIVE, nullable=False)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class OxygenTransaction(Base):
    __tablename__ = "oxygen_transactions"

    id: Mapped[uuid.UUID] = uuid_pk()
    inventory_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("oxygen_inventory.id"), nullable=False, index=True
    )
    quantity_delta: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    reason: Mapped[str] = mapped_column(String(200), nullable=False)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    created_at: Mapped[datetime] = created_at()


class Ventilator(Base):
    __tablename__ = "ventilators"

    id: Mapped[uuid.UUID] = uuid_pk()
    asset_tag: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    model: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    status: Mapped[VentilatorStatus] = mapped_column(_enum(VentilatorStatus), nullable=False, index=True)
    location: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    origin: Mapped[DataOrigin] = mapped_column(_enum(DataOrigin), default=DataOrigin.LIVE, nullable=False)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class VentilatorMaintenance(Base):
    __tablename__ = "ventilator_maintenance"

    id: Mapped[uuid.UUID] = uuid_pk()
    ventilator_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ventilators.id"), nullable=False, index=True
    )
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    performed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hospital_staff.id")
    )
    created_at: Mapped[datetime] = created_at()
