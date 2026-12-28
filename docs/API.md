# MediFlow API Documentation

Base URL: `http://localhost:8000` (or via Vite/Nginx proxy). OpenAPI UI: `/docs`.

## Operations & Health
- `GET /health` — Process liveness check (no DB).
- `GET /ready` — PostgreSQL and Redis readiness check. Returns `503` if either is unavailable.
- `GET /metrics` — Prometheus metrics (`mediflow_http_requests_total`).
- `GET /api/v1` — Capability metadata (`agents_implemented: true`, `orchestrator: "deterministic-python"`).
- `WS /ws/live` — Live operational event stream.

## Authentication (`/auth`)
- `POST /auth/patient/register` — Register a patient, issue JWT (`PATIENT`).
- `POST /auth/patient/login` — Patient sign-in, issue JWT.
- `GET /auth/patient/me` — Read own patient profile (`profile.read_self`).
- `PUT /auth/patient/profile` — Update own patient profile (`profile.update_self`).
- `POST /auth/patient/forgot-password` — Issue time-limited reset token (30 min).
- `POST /auth/patient/reset-password` — Reset password using valid token.
- `POST /auth/hospital/login` — Hospital staff sign-in, issue JWT with role permissions.
- `GET /auth/hospital/me` — Current staff identity and permissions.
- `GET /auth/hospital/roles` — RBAC roles and permission matrix.

## Doctors & Departments
- `GET /departments`, `POST /departments` (`doctors.manage`)
- `GET /doctors`, `GET /doctors/{doctor_id}`, `POST /doctors` (`doctors.manage`), `PUT /doctors/{doctor_id}` (`doctors.manage`), `DELETE /doctors/{doctor_id}` (`doctors.manage`)
- `POST /doctors/{doctor_id}/schedules` (`doctors.manage`), `GET /doctors/{doctor_id}/slots?date=YYYY-MM-DD`

## Appointments (`/appointments`)
- `POST /appointments` — Book slot using Redis `SET NX EX 30s` lock + PostgreSQL `uq_active_doctor_slot` + `idempotency_key`. Generates confirmation PDF.
- `GET /appointments` — List own (patient) or all (staff with `appointments.read`).
- `GET /appointments/{booking_id}`, `PUT /appointments/{booking_id}/cancel`, `PUT /appointments/{booking_id}/reschedule`, `GET /appointments/{booking_id}/confirmation-pdf`.

## Triage (`/triage`)
- `POST /triage/score` — Deterministic symptom scoring (`0-100`, `LOW`/`MODERATE`/`HIGH`/`EMERGENCY`, warning indicators, emergency guidance, non-diagnostic disclaimer).
- `GET /triage/levels`, `GET /triage/history`.

## Resources (`/resources`)
- `GET /resources/beds`, `GET /resources/beds/stats`, `POST /resources/beds/{bed_id}/assign` (`beds.assign`), `POST /resources/beds/{bed_id}/status` (`beds.update_status`), `POST /resources/beds/transfer` (`beds.assign`).
- `GET /resources/oxygen`, `POST /resources/oxygen` (`oxygen.manage`), `POST /resources/oxygen/{item_id}/transaction` (`oxygen.manage`).
- `GET /resources/ventilators`, `POST /resources/ventilators` (`ventilators.manage`), `POST /resources/ventilators/{vent_id}/status` (`ventilators.manage`).

## AI Agents & Human Approval (`/agents`)
- `POST /agents/run` (`agents.run`) — Run deterministic orchestrator across `ClinicalAgent`, `ResourceAgent`, `SafetyAgent`.
- `GET /agents/health` (`agents.read`), `GET /agents/traces` (`agents.read`).
- `GET /agents/approvals`, `POST /agents/approvals/{id}/approve`, `POST /agents/approvals/{id}/reject`, `POST /agents/approvals/{id}/expire`.
