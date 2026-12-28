"""Agent 2: AppointmentAgent — doctor discovery, slot availability, and booking proposals."""

from typing import Any

from agents.providers import LLMProvider, MockProvider
from agents.schemas import AgentOutput, ProposedAction, ToolCallRecord
from agents.tools.registry import ToolRegistry


class AppointmentAgent:
    name = "AppointmentAgent"

    def __init__(self, registry: ToolRegistry, provider: LLMProvider | None = None) -> None:
        self.registry = registry
        self.provider = provider or MockProvider()

    def run(self, prompt: str, context: dict[str, Any] | None = None) -> AgentOutput:
        ctx = context or {}
        tool_records: list[ToolCallRecord] = []

        doctors, r1 = self.registry.invoke(
            self.name,
            "search_doctors",
            specialization=ctx.get("specialization", ""),
            department_code=ctx.get("department_code", ""),
        )
        tool_records.append(r1)

        proposed_action: ProposedAction | None = None
        availability = None
        if ctx.get("doctor_id") and ctx.get("starts_at"):
            availability, r2 = self.registry.invoke(
                self.name,
                "check_appointment_availability",
                doctor_id=str(ctx["doctor_id"]),
                starts_at_iso=str(ctx["starts_at"]),
            )
            tool_records.append(r2)
            if availability.get("available") and ctx.get("patient_id"):
                prop_data, r3 = self.registry.invoke(
                    self.name,
                    "create_booking_proposal",
                    patient_id=str(ctx["patient_id"]),
                    doctor_id=str(ctx["doctor_id"]),
                    starts_at_iso=str(ctx["starts_at"]),
                    reason=ctx.get("reason") or prompt[:200],
                )
                tool_records.append(r3)
                proposed_action = ProposedAction(
                    action_type="booking.create",
                    requesting_agent=self.name,
                    reference=f"doctor:{ctx['doctor_id']}",
                    reason=f"Appointment booking proposed for patient {ctx['patient_id']}",
                    supporting_facts=prop_data,
                    risk_category="MEDIUM",
                    requires_approval=True,
                )

        summary = f"Found {len(doctors)} active doctor(s)."
        if availability is not None:
            summary += f" Slot available: {availability.get('available')}."
        explanation = self.provider.generate_explanation(prompt, {"summary": summary})

        return AgentOutput(
            agent_name=self.name,
            status="COMPLETED",
            summary=explanation.text,
            data={"doctors": doctors, "availability": availability},
            tool_calls=tool_records,
            proposed_action=proposed_action,
            handoff_to="SafetyAgent" if proposed_action else None,
        )
