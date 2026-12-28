# MediFlow Database Architecture

PostgreSQL 15+ (TimescaleDB image) is the authoritative operational store. Schema is managed via SQLAlchemy (`database/models/`) and Alembic (`database/migrations/`).

## Operational Tables (20+ tables)
- Identity & RBAC: `roles`, `permissions`, `role_permissions`, `patients`, `hospital_staff`, `password_reset_tokens`.
- Clinical & Booking: `departments`, `doctors`, `doctor_schedules`, `appointments`, `symptom_assessments`.
- Resources: `wards`, `beds`, `admissions`, `oxygen_inventory`, `oxygen_transactions`, `ventilators`, `ventilator_maintenance`.
- Agents, Approval & Audit: `agent_traces`, `approval_requests`, `audit_logs`, `notifications`.
- Time-series (TimescaleDB consumer): `operational_events` populated by `services/analytics_service/main.py`.

## Key Constraints
- `uq_active_doctor_slot`: Partial unique index on `appointments (doctor_id, starts_at) WHERE status IN ('REQUESTED', 'CONFIRMED')`.
- `audit_logs`: PostgreSQL trigger rejects `UPDATE` and `DELETE` (append-only).
- `approval_requests.idempotency_key`: Unique constraint preventing duplicate approval requests.
