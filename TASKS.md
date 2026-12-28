# MediFlow tasks

## Phase 1 — Architecture and skeleton

- [x] Inspect the repository and record the architecture
- [x] Shared event contract and RBAC catalogue
- [x] SQLAlchemy models and initial Alembic migration
- [x] FastAPI health, readiness, and metrics
- [x] Design system and public website shell
- [x] Patient and hospital navigation shells
- [x] Docker Compose for PostgreSQL, Redis, API, and web
- [x] Unit tests passing
- [x] Frontend production build passing
- [x] API and web running locally

## Phase 2 — UI

- [x] Patient dashboard, booking, assessment, and history screens
- [x] Hospital overview through settings, with loading, empty, and error states
- [x] Charts wired to an explicit data source
- [x] Responsive check on desktop and mobile widths

## Phase 3 — Backend

- [x] Patient and staff authentication, password reset, JWT expiry
- [x] RBAC checks on every sensitive route
- [x] Doctor, department, and schedule management
- [x] Appointment booking with Redis `SET NX EX` and a PostgreSQL uniqueness rule
- [x] Bed, oxygen, and ventilator persistence
- [x] Confirmation PDF generation
- [x] Development seed that marks simulated rows and does not ship a public admin password

## Phase 4 — Agents

- [x] Deterministic symptom scoring shared by the API and the Clinical Agent
- [x] ClinicalAgent, ResourceAgent, SafetyAgent, each with an allowlisted tool set
- [x] Deterministic orchestrator and explicit handoffs
- [x] Provider interface and MockProvider
- [x] Structured traces without chain-of-thought text

## Phase 5 — Approval

- [x] Policy engine
- [x] Approval lifecycle: pending, approved, rejected, expired, executed
- [x] Human approval console
- [x] Idempotent execution and rejection that cannot execute
- [x] Audit log writes

## Phase 6 — Events

- [x] Kafka and ten topics
- [x] Booking, triage, slot, notification, and analytics consumers
- [x] MinIO for PDFs
- [x] TimescaleDB history
- [x] WebSocket live updates

## Phase 7 — Observability

- [x] Analytics API from persisted data
- [x] Prometheus scrape and Grafana dashboards
- [x] Agent and approval statistics

## Phase 8 — Release checks

- [x] Backend, integration, and 16 golden-scenario tests
- [x] `docker compose up --build -d` full stack definition
- [x] API, security, database, agent, and demo documents matching the code
