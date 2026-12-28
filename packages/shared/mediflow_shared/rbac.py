"""Role and permission catalogue.

This is the only RBAC matrix in the repository. The database seed copies it.
Patients are accounts in the patients table, not rows in hospital_staff.
The PATIENT role exists so the catalogue matches the product language.
"""

ROLES = (
    "SUPER_ADMIN",
    "ADMIN",
    "DOCTOR",
    "NURSE",
    "RESOURCE_MANAGER",
    "OPERATIONS_MANAGER",
    "RECEPTIONIST",
    "PATIENT",
)

PERMISSIONS = (
    "profile.read_self",
    "profile.update_self",
    "appointments.read_self",
    "appointments.create_self",
    "appointments.cancel_self",
    "assessments.create_self",
    "assessments.read_self",
    "patients.read",
    "patients.register",
    "appointments.read",
    "appointments.manage",
    "doctors.read",
    "doctors.manage",
    "beds.read",
    "beds.update_status",
    "beds.assign",
    "oxygen.read",
    "oxygen.manage",
    "ventilators.read",
    "ventilators.manage",
    "approvals.review_clinical",
    "approvals.review_resource",
    "alerts.read",
    "analytics.read",
    "audit.read",
    "staff.manage",
    "settings.manage",
    "agents.read",
    "agents.run",
)

_PATIENT = frozenset(
    {
        "profile.read_self",
        "profile.update_self",
        "appointments.read_self",
        "appointments.create_self",
        "appointments.cancel_self",
        "assessments.create_self",
        "assessments.read_self",
    }
)

_RECEPTIONIST = frozenset(
    {
        "patients.read",
        "patients.register",
        "appointments.read",
        "appointments.manage",
        "doctors.read",
    }
)

_NURSE = frozenset(
    {
        "patients.read",
        "appointments.read",
        "doctors.read",
        "beds.read",
        "beds.update_status",
        "oxygen.read",
        "ventilators.read",
        "alerts.read",
    }
)

_DOCTOR = frozenset(
    {
        "patients.read",
        "appointments.read",
        "appointments.manage",
        "doctors.read",
        "beds.read",
        "oxygen.read",
        "ventilators.read",
        "approvals.review_clinical",
        "alerts.read",
        "analytics.read",
        "agents.read",
    }
)

_RESOURCE_MANAGER = frozenset(
    {
        "beds.read",
        "beds.update_status",
        "beds.assign",
        "oxygen.read",
        "oxygen.manage",
        "ventilators.read",
        "ventilators.manage",
        "approvals.review_resource",
        "alerts.read",
        "analytics.read",
        "agents.read",
    }
)

_OPERATIONS_MANAGER = frozenset(
    {
        "patients.read",
        "appointments.read",
        "doctors.read",
        "beds.read",
        "oxygen.read",
        "ventilators.read",
        "approvals.review_resource",
        "alerts.read",
        "analytics.read",
        "audit.read",
        "agents.read",
        "agents.run",
    }
)

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "SUPER_ADMIN": frozenset(PERMISSIONS),
    "ADMIN": frozenset(PERMISSIONS),
    "DOCTOR": _DOCTOR,
    "NURSE": _NURSE,
    "RESOURCE_MANAGER": _RESOURCE_MANAGER,
    "OPERATIONS_MANAGER": _OPERATIONS_MANAGER,
    "RECEPTIONIST": _RECEPTIONIST,
    "PATIENT": _PATIENT,
}


def permissions_for(role: str) -> frozenset[str]:
    try:
        return ROLE_PERMISSIONS[role]
    except KeyError as exc:
        known = ", ".join(ROLES)
        raise ValueError(f"Unknown role '{role}'. Expected one of: {known}") from exc
