"""Agent 1: ClinicalAgent — non-diagnostic symptom guidance, doctor discovery, and booking proposals."""

from typing import Any

from agents.providers import LLMProvider, MockProvider
from agents.schemas import AgentOutput, ProposedAction, ToolCallRecord
from agents.tools.registry import ToolRegistry


class ClinicalAgent:
    name = "ClinicalAgent"

    def __init__(self, registry: ToolRegistry, provider: LLMProvider | None = None) -> None:
        self.registry = registry
        self.provider = provider or MockProvider()

    def run(self, prompt: str, context: dict[str, Any] | None = None) -> AgentOutput:
        ctx = context or {}
        tool_records: list[ToolCallRecord] = []

        # 1. Deterministic symptom assessment
        symptoms = ctx.get("symptoms") or prompt
        duration = ctx.get("duration", "")
        patient_context = ctx.get("patient_context", "")
        assessment, rec1 = self.registry.invoke(
            self.name,
            "symptom_assessment",
            symptoms=symptoms,
            duration=duration,
            context=patient_context,
        )
        tool_records.append(rec1)

        # 2. Search matching doctors
        dept_code = assessment.get("recommended_department", "")
        doctors, rec2 = self.registry.invoke(
            self.name,
            "search_doctors",
            specialization=ctx.get("specialization", ""),
            department_code="" if dept_code == "EMERGENCY" else dept_code,
        )
        tool_records.append(rec2)

        # 3. Optional booking proposal if explicit booking details provided
        proposed_action: ProposedAction | None = None
        if ctx.get("doctor_id") and ctx.get("patient_id") and ctx.get("starts_at"):
            avail, rec3 = self.registry.invoke(
                self.name,
                "check_appointment_availability",
                doctor_id=str(ctx["doctor_id"]),
                starts_at_iso=str(ctx["starts_at"]),
            )
            tool_records.append(rec3)
            if avail.get("available"):
                prop_data, rec4 = self.registry.invoke(
                    self.name,
                    "create_booking_proposal",
                    patient_id=str(ctx["patient_id"]),
                    doctor_id=str(ctx["doctor_id"]),
                    starts_at_iso=str(ctx["starts_at"]),
                    reason=ctx.get("reason") or symptoms[:200],
                )
                tool_records.append(rec4)
                proposed_action = ProposedAction(
                    action_type="booking.create",
                    requesting_agent=self.name,
                    reference=f"doctor:{ctx['doctor_id']}",
                    reason=f"Booking requested for patient {ctx['patient_id']}",
                    supporting_facts={**prop_data, "acuity_score": assessment["acuity_score"], "level": assessment["level"]},
                    risk_category="MEDIUM",
                    requires_approval=True,
                )

        handoff_to = "ResourceAgent" if (assessment.get("emergency_guidance") or ctx.get("check_resources")) else None

        facts_for_explanation = {
            "summary": assessment["explanation"],
            "level": assessment["level"],
            "acuity_score": assessment["acuity_score"],
            "doctors_found": len(doctors),
        }
        explanation = self.provider.generate_explanation(prompt, facts_for_explanation)

        return AgentOutput(
            agent_name=self.name,
            status="COMPLETED",
            summary=explanation.text,
            data={
                "assessment": assessment,
                "available_doctors": doctors,
                "disclaimer": assessment["disclaimer"],
            },
            tool_calls=tool_records,
            proposed_action=proposed_action,
            handoff_to=handoff_to,
        )
