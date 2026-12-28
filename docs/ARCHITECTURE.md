# MediFlow architecture

Phase 1 status: skeleton only. Boxes marked later are design, not running code.

## System context

```mermaid
flowchart LR
  publicSite[Public site]
  patientPortal[Patient portal]
  hospitalErp[Hospital ERP]
  api[FastAPI gateway]
  pg[(PostgreSQL)]
  redis[(Redis)]
  orchestrator[Deterministic orchestrator]
  clinical[ClinicalAgent]
  resource[ResourceAgent]
  safety[SafetyAgent]
  kafka[Kafka]
  consumers[Five consumers]
  timescale[(TimescaleDB)]
  minio[(MinIO)]

  publicSite --> api
  patientPortal --> api
  hospitalErp --> api
  api --> pg
  api --> redis
  api --> orchestrator
  orchestrator --> clinical
  orchestrator --> resource
  orchestrator --> safety
  api --> kafka
  kafka --> consumers
  consumers --> timescale
  consumers --> minio
  consumers --> pg
```

The web, API, PostgreSQL, and Redis boxes exist in this build. The orchestrator, agents, Kafka, consumers, Timescale history, and MinIO do not.

## Request path

A person calls the API. The API authenticates them and checks the RBAC catalogue. If the action needs an agent, the orchestrator classifies the request with deterministic rules and calls one specialist. The specialist may call only its allowlisted tools. A proposal that changes hospital state goes to the Safety Agent, then to a human approval. The API executes the change only after approval, then writes an audit row and publishes an event.

Agents do not talk to each other in an open loop. The orchestrator performs each handoff in code.

## Agents

| Name | May propose | Must not do |
| --- | --- | --- |
| ClinicalAgent | Assessment explanation, doctor search, booking proposal | Diagnose, prescribe, or compute the acuity score |
| ResourceAgent | Inventory reading, forecast, allocation proposal | Assign a bed, change oxygen, or change a ventilator |
| SafetyAgent | Policy result, approval request, alert route | Approve its own proposal or execute a rejected action |

Tool lists from the brief are the allowlist. They are not implemented yet. A tool call outside that list will be a failed test in Phase 4.

The orchestrator lives at `agents/orchestrator.py` when Phase 4 starts. It is ordinary Python.

## Event contract

`EventEnvelope` v1.0 is a Pydantic model in `packages/shared/mediflow_shared/events.py`. Topics:

1. `booking.created`
2. `triage.scored`
3. `slot.updated`
4. `bed.updated`
5. `oxygen.updated`
6. `ventilator.updated`
7. `resource.alert`
8. `agent.traces`
9. `approval.updated`
10. `notification.created`

PostgreSQL is the source of truth for bookings and inventory. Kafka delivers changes to other services. Consumers must ignore duplicate `event_id` values.

## Data

Operational tables are registered on `database.models.Base`. Rows that can be demonstrated are tagged `LIVE` or `SIMULATED`. Application inserts default to `LIVE`. A future seed must set `SIMULATED` explicitly.

Active appointment slots are unique per doctor in PostgreSQL:

```sql
CREATE UNIQUE INDEX uq_active_doctor_slot
ON appointments (doctor_id, starts_at)
WHERE status IN ('REQUESTED', 'CONFIRMED');
```

`audit_logs` rejects `UPDATE` and `DELETE` with a PostgreSQL trigger. SQLite tests do not create that trigger, so they do not prove the database rule.

Redis will hold a 30-second slot lock (`SET NX EX`) in Phase 3. The lock is a courtesy; the unique index decides the booking.

Password hashes and reset token hashes are the only credential fields. No API key is stored in a table.

## Access control

Roles: `ADMIN`, `DOCTOR`, `NURSE`, `RESOURCE_MANAGER`, `RECEPTIONIST`, `PATIENT`.

The matrix is `mediflow_shared.rbac.ROLE_PERMISSIONS`. Patients are stored in `patients`, not `hospital_staff`. Phase 3 must load permissions from this module at request time rather than hard-coding a second list in the route handlers.

Sensitive resource changes require both a permission and, where the policy says so, an approval. Permission alone will not assign a bed.

## API surface in this build

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Process is up. Does not touch the database. |
| GET | `/ready` | PostgreSQL and Redis both answer. |
| GET | `/metrics` | Prometheus text for request counts. |
| GET | `/api/v1` | Capability document. `agents_implemented` is false. |
| GET | `/docs` | Generated OpenAPI. |

Domain routes from the brief are not mounted. Adding a route that returns static hospital statistics is out of policy.

## Frontend

Tailwind tokens use the brief palette: navy `#102A43`, blue `#2563EB`, teal `#0D9488`, canvas `#F8FAFC`, ink `#172B4D`. Shared components are `Button`, `Card`, `Badge`, `PhaseNotice`, and `DemoStat`.

Home-page statistics are animated sample figures with a visible "Demonstration data" label. Portal modules render a phase notice instead of fake occupancy, inventory, or patient rows.

## Failure behavior

Database connection errors on a request return HTTP 503 and a log line. Redis failures on `/ready` do the same. The request middleware logs unexpected exceptions and re-raises them; it does not replace them with a success response.

## Security notes for later phases

- JWT signing must refuse to start if `JWT_SECRET` is shorter than 32 characters.
- Approval execution checks the caller's permission again and requires an idempotency key.
- The reviewer cannot be the agent identity that created the proposal.
- Audit inserts are the only writes to `audit_logs`.
