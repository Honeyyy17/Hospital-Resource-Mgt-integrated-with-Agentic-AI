# MediFlow Security & RBAC

- **Authentication**: JWT (`HS256`) signed with `JWT_SECRET` (minimum 32 characters enforced at runtime). Passwords hashed with `bcrypt`.
- **RBAC**: Single source of truth in `packages/shared/mediflow_shared/rbac.py` (`ADMIN`, `DOCTOR`, `NURSE`, `RESOURCE_MANAGER`, `RECEPTIONIST`, `PATIENT`).
- **No Default Admin Passwords**: Neither migrations nor `seed_rbac.py` insert default users. `database/seed/seed_demo.py` reads `DEV_STAFF_PASSWORD` / `DEV_PATIENT_PASSWORD` from the environment or generates a random local password printed once.
- **Human-in-the-Loop Invariants**:
  - AI agents cannot approve their own proposals (`verify_human_reviewer`).
  - Rejected proposals transition to `REJECTED` and can never execute.
  - Approved proposals execute atomically once (`EXECUTED`) with idempotency keys.
- **Audit Trail**: All auth events, bookings, resource mutations, agent proposals, and approval decisions are written to append-only `audit_logs`.
