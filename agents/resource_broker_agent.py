"""Agent 3: ResourceBrokerAgent — ICU/ward beds, oxygen, and ventilator monitoring & proposals."""

from typing import Any

from agents.providers import LLMProvider, MockProvider
from agents.schemas import AgentOutput, ProposedAction, ToolCallRecord
from agents.tools.registry import ToolRegistry


class ResourceBrokerAgent:
    name = "ResourceBrokerAgent"

    def __init__(self, registry: ToolRegistry, provider: LLMProvider | None = None) -> None:
        self.registry = registry
        self.provider = provider or MockProvider()

    def run(self, prompt: str, context: dict[str, Any] | None = None) -> AgentOutput:
        ctx = context or {}
        tool_records: list[ToolCallRecord] = []

        beds, r1 = self.registry.invoke(self.name, "get_bed_inventory", ward_type=ctx.get("ward_type", ""))
        tool_records.append(r1)

        wards, r2 = self.registry.invoke(self.name, "get_ward_occupancy")
        tool_records.append(r2)

        oxygen, r3 = self.registry.invoke(self.name, "get_oxygen_inventory")
        tool_records.append(r3)

        vents, r4 = self.registry.invoke(self.name, "get_ventilator_inventory")
        tool_records.append(r4)

        conflicts, r5 = self.registry.invoke(self.name, "detect_resource_conflicts")
        tool_records.append(r5)

        warnings: list[str] = []
        if beds["total"] > 0 and beds["available"] == 0:
            warnings.append("Zero beds currently available in requested scope.")
        if oxygen["low_or_empty_count"] > 0:
            warnings.append(f"{oxygen['low_or_empty_count']} oxygen inventory item(s) at LOW or EMPTY level.")
        if vents["total"] > 0 and vents["available"] == 0:
            warnings.append("Zero ventilators currently available.")

        proposed_action: ProposedAction | None = None
        requested_action = ctx.get("proposed_action_type")
        if requested_action in ("bed.assign", "oxygen.refill", "ventilator.assign", "bed.status_update", "ventilator.status_update"):
            ref = str(ctx.get("reference") or "hospital-resource")
            reason = str(ctx.get("reason") or f"ResourceBrokerAgent proposal for {requested_action}")
            prop, r6 = self.registry.invoke(
                self.name,
                "create_resource_proposal",
                action_type=requested_action,
                reference=ref,
                reason=reason,
                facts={"beds": beds, "oxygen_low": oxygen["low_or_empty_count"], "ventilators_available": vents["available"], **ctx.get("action_payload", {})},
            )
            tool_records.append(r6)
            proposed_action = ProposedAction(
                action_type=requested_action,
                requesting_agent=self.name,
                reference=ref,
                reason=reason,
                supporting_facts=prop["supporting_facts"],
                risk_category="CRITICAL" if requested_action == "ventilator.assign" else "HIGH",
                requires_approval=True,
            )
        elif oxygen["low_or_empty_count"] > 0 and (ctx.get("auto_propose_refill") or ctx.get("auto_restock")):
            low_item = next((i for i in oxygen["items"] if i["status"] in ("LOW", "EMPTY")), None)
            if low_item:
                proposed_action = ProposedAction(
                    action_type="oxygen.refill",
                    requesting_agent=self.name,
                    reference=f"oxygen:{low_item['id']}",
                    reason=f"Auto-restock triggered: '{low_item['name']}' is {low_item['status']}.",
                    supporting_facts={"item": low_item, "quantity_delta": low_item["capacity"] - low_item["available"]},
                    risk_category="HIGH",
                    requires_approval=True,
                )
        elif ctx.get("auto_assign_bed") and beds["available_bed_ids"] and ctx.get("patient_id"):
            bed_id = beds["available_bed_ids"][0]
            proposed_action = ProposedAction(
                action_type="bed.assign",
                requesting_agent=self.name,
                reference=f"bed:{bed_id}",
                reason=f"Risk-based bed allocation proposed for patient {ctx['patient_id']}.",
                supporting_facts={"bed_id": bed_id, "patient_id": str(ctx["patient_id"])},
                risk_category="HIGH",
                requires_approval=True,
            )

        summary = (
            f"Beds: {beds['available']}/{beds['total']} available ({beds['utilization_pct']}% occupied). "
            f"Oxygen low alerts: {oxygen['low_or_empty_count']}. "
            f"Ventilators available: {vents['available']}/{vents['total']}."
        )
        explanation = self.provider.generate_explanation(prompt, {"summary": summary, "warnings": warnings})

        return AgentOutput(
            agent_name=self.name,
            status="COMPLETED",
            summary=explanation.text,
            data={
                "beds": beds,
                "wards": wards,
                "oxygen": oxygen,
                "ventilators": vents,
                "conflicts": conflicts,
                "warnings": warnings,
            },
            tool_calls=tool_records,
            proposed_action=proposed_action,
            handoff_to="SurgeAgent" if warnings else ("SafetyAgent" if proposed_action else None),
        )
