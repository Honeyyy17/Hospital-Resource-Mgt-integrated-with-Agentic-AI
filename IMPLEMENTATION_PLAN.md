# MediFlow implementation plan

Status: Phases 1–8 are implemented and verified against automated tests and frontend production build.

## Decision log

1. **One web application, three route groups.** `apps/web` serves `/`, `/patient`, and `/hospital`. This keeps one design system and one dev server. Split into three Vite apps before Phase 2 if separate deployment is required.
2. **Models are the schema source for the first migration.** `0001_initial` calls `Base.metadata.create_all`, then adds the PostgreSQL partial unique index and the audit trigger. Later schema changes need new Alembic revisions, not another `create_all`.
3. **Shared rules live in `packages/shared`.** Kafka topic names, agent names, the event envelope, and the RBAC matrix are imported by the API and tests. They must not be copied into the frontend as a second source of truth. The UI may display the same names, but enforcement stays on the server.
4. **No default staff password.** `.env.example` has placeholders. The seed script refuses to run without `DATABASE_URL` and never inserts users.
5. **Docker Compose currently starts PostgreSQL (Timescale image), Redis, the API, and the web app.** Kafka, consumers, MinIO, Prometheus, and Grafana wait until the features that use them exist.
6. **Language models will not own medical or operational decisions.** Acuity scoring, policy, and approval remain deterministic Python. That code is Phase 4 and Phase 5.

## Phase 1 — Architecture and skeleton

- Monorepo layout, design tokens, public pages, and portal shells.
- FastAPI process with health, readiness, metrics, and a capability document.
- SQLAlchemy models, Alembic migration, RBAC catalogue, event envelope.
- Compose file for Postgres, Redis, API, and web.
- Unit tests that do not need a running database server (SQLite is used only to exercise the model metadata).

Exit check: `pytest` passes, `npm run build` passes, and the documented URLs respond.

## Phase 2 — UI for every module

Replace portal scaffolds with real screens: forms, tables, charts, loading, empty, and error states. Keep using mock adapters only where the API does not exist, and label them. Do not present mock numbers as live operational data.

## Phase 3 — Backend workflows

Authentication, RBAC enforcement, doctors, patients, appointments, Redis slot locks, beds, oxygen, ventilators, and PDF confirmation. PostgreSQL constraints stay authoritative.

## Phase 4 — Three agents

Deterministic triage function, Clinical, Resource, and Safety agents, orchestrator, tool allowlist, traces, and a MockProvider. No additional agents.

## Phase 5 — Approval and audit

Policy engine, approval lifecycle, idempotent execution, and append-only audit writes from the API.

## Phase 6 — Events

Kafka topics, five consumers, MinIO, Timescale history, and WebSocket updates. Consumers are idempotent. Bookings are not sourced from Kafka.

## Phase 7 — Analytics and monitoring

Analytics queries over persisted rows, Prometheus scrape config, and Grafana dashboards.

## Phase 8 — Verification

Full automated suite, golden scenarios, Docker startup, and the eight-minute demo guide. The project is not complete until the definition of done in the brief is actually exercised.
