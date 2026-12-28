# MediFlow Three-Agent AI Network

MediFlow strictly enforces a **maximum of three AI agents** coordinated by **one deterministic Python orchestrator** (`agents/orchestrator.py`).

## Agents
1. **ClinicalAgent (`agents/clinical_agent.py`)**
   - Allowlisted tools: `symptom_assessment`, `search_doctors`, `search_appointment_slots`, `check_appointment_availability`, `create_booking_proposal`, `get_patient_appointments`, `get_doctor_details`.
   - Never diagnoses, prescribes, or computes acuity scores via LLM (uses `mediflow_shared.triage.score_symptoms`).
2. **ResourceAgent (`agents/resource_agent.py`)**
   - Allowlisted tools: `get_bed_inventory`, `get_ward_occupancy`, `get_oxygen_inventory`, `get_ventilator_inventory`, `get_resource_history`, `forecast_resource_demand`, `create_resource_proposal`, `detect_resource_conflicts`.
   - Never directly mutates beds, oxygen, or ventilators.
3. **SafetyAgent (`agents/safety_agent.py`)**
   - Allowlisted tools: `validate_action`, `check_user_permissions`, `evaluate_policy`, `create_approval_request`, `route_hospital_alert`, `check_duplicate_alert`, `record_audit_event`, `execute_approved_action`.
   - Validates proposals against `agents/policy.py`, creates `ApprovalRequest` rows, and prevents duplicate alerts.

## Provider Abstraction (`agents/providers/`)
- `MockProvider`: Deterministic offline mode (`LLM_PROVIDER=mock`).
- `OllamaProvider`: Local Ollama integration with automatic fallback to `MockProvider` on failure.

## Approval Lifecycle
`PENDING -> APPROVED -> EXECUTED` | `PENDING -> REJECTED` | `PENDING -> EXPIRED`.
Human staff identity and RBAC permissions are verified at both approval and execution time.
