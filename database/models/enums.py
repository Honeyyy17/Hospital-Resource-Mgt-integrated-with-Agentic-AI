import enum


class DataOrigin(str, enum.Enum):
    LIVE = "LIVE"
    SIMULATED = "SIMULATED"


class AccountType(str, enum.Enum):
    PATIENT = "PATIENT"
    STAFF = "STAFF"


class AppointmentStatus(str, enum.Enum):
    REQUESTED = "REQUESTED"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"
    RESCHEDULED = "RESCHEDULED"


class BedStatus(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    OCCUPIED = "OCCUPIED"
    RESERVED = "RESERVED"
    CLEANING = "CLEANING"
    MAINTENANCE = "MAINTENANCE"


class WardType(str, enum.Enum):
    GENERAL = "GENERAL"
    ICU = "ICU"
    CCU = "CCU"


class AdmissionStatus(str, enum.Enum):
    ADMITTED = "ADMITTED"
    DISCHARGED = "DISCHARGED"
    TRANSFERRED = "TRANSFERRED"


class OxygenItemType(str, enum.Enum):
    CYLINDER = "CYLINDER"
    BULK_TANK = "BULK_TANK"
    MANIFOLD = "MANIFOLD"


class OxygenStatus(str, enum.Enum):
    IN_SERVICE = "IN_SERVICE"
    LOW = "LOW"
    EMPTY = "EMPTY"
    REFILLING = "REFILLING"


class VentilatorStatus(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    IN_USE = "IN_USE"
    MAINTENANCE = "MAINTENANCE"
    OUT_OF_SERVICE = "OUT_OF_SERVICE"


class ApprovalStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    EXECUTED = "EXECUTED"
    FAILED = "FAILED"


class RiskCategory(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class TraceStatus(str, enum.Enum):
    RECORDED = "RECORDED"
    PROPOSED = "PROPOSED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    REJECTED = "REJECTED"
    EXECUTED = "EXECUTED"
    FAILED = "FAILED"


class ProposingAgent(str, enum.Enum):
    TRIAGE = "TriageAgent"
    APPOINTMENT = "AppointmentAgent"
    RESOURCE_BROKER = "ResourceBrokerAgent"
    SURGE = "SurgeAgent"
    ALERT_ROUTING = "AlertRoutingAgent"
    SAFETY = "SafetyAgent"


class TraceActor(str, enum.Enum):
    TRIAGE = "TriageAgent"
    APPOINTMENT = "AppointmentAgent"
    RESOURCE_BROKER = "ResourceBrokerAgent"
    SURGE = "SurgeAgent"
    ALERT_ROUTING = "AlertRoutingAgent"
    SAFETY = "SafetyAgent"
    ORCHESTRATOR = "Orchestrator"
