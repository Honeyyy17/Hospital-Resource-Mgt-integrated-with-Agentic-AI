"""Agent 5: AlertRoutingAgent — department/staff routing, deduplication, and escalation."""

from typing import Any

from agents.providers import LLMProvider, MockProvider
from agents.schemas import AgentOutput, ToolCallRecord
from agents.tools.registry import ToolRegistry


class AlertRoutingAgent:
    name = "AlertRoutingAgent"

    def __init__(self, registry: ToolRegistry, provider: LLMProvider | None = None) -> None:
        self.registry = registry
        self.provider = provider or MockProvider()

    def run(
        self,
        prompt: str,
        *,
        warnings: list[str] | None = None,
        context: dict[str, Any] | None = None,
    ) -> AgentOutput:
        ctx = context or {}
        tool_records: list[ToolCallRecord] = []

        staff, r1 = self.registry.invoke(self.name, "staff_directory", role_filter=ctx.get("role_filter", ""))
        tool_records.append(r1)

        routed_alerts: list[dict] = []
        suppressed = 0
        alerts_to_send = list(warnings or [])
        if not alerts_to_send and ctx.get("alert_message"):
            alerts_to_send.append(str(ctx["alert_message"]))

        for msg in alerts_to_send[:3]:
            is_dup, r_dup = self.registry.invoke(
                self.name,
                "check_duplicate_alert",
                dedup_key=f"alert:{msg[:64]}",
            )
            tool_records.append(r_dup)
            if is_dup:
                suppressed += 1
                continue
            tool_name = "escalate_alert" if ctx.get("escalate") else "route_hospital_alert"
            kwargs = {"title": "Operational Alert", "body": msg}
            if tool_name == "route_hospital_alert":
                kwargs["category"] = "RESOURCE_ALERT"
            res, r_send = self.registry.invoke(self.name, tool_name, **kwargs)
            tool_records.append(r_send)
            routed_alerts.append(res)

        summary = f"Routed {len(routed_alerts)} alert(s) to {len(staff)} active staff; suppressed {suppressed} duplicate(s)."
        explanation = self.provider.generate_explanation(prompt, {"summary": summary})

        return AgentOutput(
            agent_name=self.name,
            status="COMPLETED",
            summary=explanation.text,
            data={"routed_alerts": routed_alerts, "suppressed": suppressed, "staff_count": len(staff)},
            tool_calls=tool_records,
            handoff_to="SafetyAgent",
        )
