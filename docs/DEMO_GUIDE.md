# MediFlow 8-Minute Capstone Demonstration Runbook

1. **Startup (1 min)**:
   - Copy `.env.example` to `.env` and set `POSTGRES_PASSWORD`, `JWT_SECRET`, `MINIO_SECRET_KEY`, and `GRAFANA_ADMIN_PASSWORD`.
   - Run `docker compose up --build -d`.
   - Seed reference RBAC + demo data: `python database/seed/seed_demo.py` (note generated local dev credentials).
2. **Public Website (1 min)**: Open `http://localhost:8080`, walk through Home, Services, Find Doctors, and 3-agent architecture overview.
3. **Patient Portal & Deterministic Triage (1.5 min)**:
   - Register/sign in at `/login`, open `/patient/assessment`, test mild symptoms vs red-flag symptoms (`chest pain and difficulty breathing`) to show immediate emergency guidance and non-diagnostic disclaimer.
4. **Concurrent-Safe Booking & PDF (1.5 min)**:
   - Open `/patient/book`, select a doctor, date, and slot, confirm booking, and download the generated PDF confirmation.
5. **Hospital ERP Resources & Agent Operations (1.5 min)**:
   - Sign in as Hospital Staff, open `/hospital/overview`, `/hospital/beds`, `/hospital/oxygen`, and `/hospital/agents`.
   - Run the Deterministic Orchestrator (`oxygen.refill` or `bed.assign`) and inspect the structured `AgentTrace` table.
6. **Human Approval Center & Audit Logs (1.5 min)**:
   - Open `/hospital/approvals`, approve one proposal (verify `EXECUTED` + resource update), reject a second proposal with a mandatory reason, and inspect `/hospital/audit`, `/hospital/analytics`, and Grafana (`http://localhost:3000`).
