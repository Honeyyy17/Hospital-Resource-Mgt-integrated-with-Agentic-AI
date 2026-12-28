"""Importing this package registers every table on Base.metadata."""

from database.models.base import Base
from database.models.clinical import (
    Appointment,
    Department,
    Doctor,
    DoctorSchedule,
    SymptomAssessment,
)
from database.models.identity import (
    HospitalStaff,
    PasswordResetToken,
    Patient,
    Permission,
    Role,
    RolePermission,
)
from database.models.operations import AgentTrace, ApprovalRequest, AuditLog, DailyReport, Notification, OutboxEvent
from database.models.resources import (
    Admission,
    Bed,
    OxygenInventory,
    OxygenTransaction,
    Ventilator,
    VentilatorMaintenance,
    Ward,
)

__all__ = [
    "Admission",
    "AgentTrace",
    "Appointment",
    "ApprovalRequest",
    "AuditLog",
    "Base",
    "Bed",
    "DailyReport",
    "Department",
    "Doctor",
    "DoctorSchedule",
    "HospitalStaff",
    "Notification",
    "OutboxEvent",
    "OxygenInventory",
    "OxygenTransaction",
    "PasswordResetToken",
    "Patient",
    "Permission",
    "Role",
    "RolePermission",
    "SymptomAssessment",
    "Ventilator",
    "VentilatorMaintenance",
    "Ward",
]
