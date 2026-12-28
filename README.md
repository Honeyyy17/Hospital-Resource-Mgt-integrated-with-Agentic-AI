# MediFlow

Event-driven hospital operations with three specialized AI agents (`ClinicalAgent`, `ResourceAgent`, `SafetyAgent`), one deterministic Python orchestrator (`agents/orchestrator.py`), and mandatory human-in-the-loop approval guardrails.

## Implemented Capabilities

- **Public Website (`/`)**: Home, About, Services, Find Doctors, and separate Patient/Staff Login & Registration (`/login`).
- **Patient Portal (`/patient/*`)**: Dashboard, Doctor Discovery, Concurrent-safe Appointment Booking (Redis `SET NX EX 30s` lock + PostgreSQL unique constraint + PDF confirmation), Deterministic Symptom Assessment (non-diagnostic), Appointment History (PDF download, cancel, reschedule), Profile, and Notifications.
- **Hospital ERP (`/hospital/*`)**: Overview, Patient Management, Appointments, Doctor Management, Bed Management, ICU Management, Oxygen Management, Ventilator Management, AI Agent Operations (3-agent console + structured traces), Human Approval Center (`PENDING -> APPROVED -> EXECUTED` / `REJECTED`), Notifications (`/ws/live` WebSocket), Analytics (Recharts + CSV export), Append-only Audit Logs, Staff Management, and Settings.
- **Event Streaming & Observability**: `EventEnvelope v1.0` across 10 Kafka topics, 5 idempotent consumer services (`booking_service`, `triage_engine`, `slot_manager`, `notification_service`, `analytics_service`), MinIO PDF storage, TimescaleDB event history, Prometheus (`/metrics`), and Grafana.

## Local Development

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r services\api-gateway\requirements.txt -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -v

cd apps\web
npm install
npm run build
npm run dev
```

Start the API gateway in a second terminal:

```powershell
$env:PYTHONPATH = "$PWD;$PWD\packages\shared;$PWD\services\api-gateway"
$env:JWT_SECRET = "replace-with-a-32-char-random-secret-key"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --app-dir services\api-gateway --port 8000
```

## Docker Compose (Full Stack)

```powershell
Copy-Item .env.example .env
# Edit .env to set POSTGRES_PASSWORD, JWT_SECRET, MINIO_SECRET_KEY, and GRAFANA_ADMIN_PASSWORD
docker compose up --build -d
```

Seed reference RBAC and demo data (no hardcoded public admin password):

```powershell
$env:PYTHONPATH = "$PWD;$PWD\packages\shared;$PWD\services\api-gateway"
$env:DATABASE_URL = "postgresql+psycopg://mediflow:<password>@localhost:5432/mediflow"
.\.venv\Scripts\python.exe database\seed\seed_demo.py
```

- Web UI: http://localhost:8080
- FastAPI Docs: http://localhost:8000/docs
- Kafka UI: http://localhost:8085
- MinIO Console: http://localhost:9001
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/API.md](docs/API.md), [docs/AGENTS.md](docs/AGENTS.md), [docs/DATABASE.md](docs/DATABASE.md), [docs/SECURITY.md](docs/SECURITY.md), and [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md).
Hospital Staff (ADMIN): admin@mediflow.local / JGN151N9XMt8DKy0