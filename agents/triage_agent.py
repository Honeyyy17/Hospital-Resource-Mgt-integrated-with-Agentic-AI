"""Agent 1: TriageAgent — non-diagnostic symptom intake, deterministic scoring, and escalation."""

from typing import Any

from agents.providers import LLMProvider, MockProvider
from agents.schemas import AgentOutput, ToolCallRecord
from agents.tools.registry import ToolRegistry


class TriageAgent:
    name = "TriageAgent"

    def __init__(self, registry: ToolRegistry, provider: LLMProvider | None = None) -> None:
        self.registry = registry
        self.provider = provider or MockProvider()

    def run(self, prompt: str, context: dict[str, Any] | None = None) -> AgentOutput:
        ctx = context or {}
        tool_records: list[ToolCallRecord] = []

        symptoms = ctx.get("symptoms") or prompt
        duration = ctx.get("duration", "")
        patient_context = ctx.get("patient_context", "")

        assessment, r1 = self.registry.invoke(
            self.name,
            "symptom_assessment",
            symptoms=symptoms,
            duration=duration,
            context=patient_context,
        )
        tool_records.append(r1)

        history = None
        if ctx.get("patient_id"):
            history, r2 = self.registry.invoke(
                self.name,
                "patient_history_lookup",
                patient_id=str(ctx["patient_id"]),
            )
            tool_records.append(r2)

        guideline, r3 = self.registry.invoke(
            self.name,
            "guideline_retriever",
            level=assessment["level"],
        )
        tool_records.append(r3)

        missing_info = []
        if not duration:
            missing_info.append("symptom_duration")
        if not patient_context:
            missing_info.append("clinical_context")

        handoff_to = None
        if assessment.get("emergency_guidance") or ctx.get("check_resources"):
            handoff_to = "ResourceBrokerAgent"
        elif ctx.get("doctor_id") or "book" in prompt.lower() or "doctor" in prompt.lower():
            handoff_to = "AppointmentAgent"

        explanation = self.provider.generate_explanation(
            prompt,
            {
                "summary": assessment["explanation"],
                "level": assessment["level"],
                "acuity_score": assessment["acuity_score"],
            },
        )

        return AgentOutput(
            agent_name=self.name,
            status="COMPLETED",
            summary=explanation.text,
            data={
                "assessment": assessment,
                "history": history,
                "guideline": guideline,
                "missing_information": missing_info,
                "disclaimer": assessment["disclaimer"],
            },
            tool_calls=tool_records,
            handoff_to=handoff_to,
        )
