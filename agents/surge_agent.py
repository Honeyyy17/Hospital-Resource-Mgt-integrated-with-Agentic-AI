"""Agent 4: SurgeAgent — occupancy trends, short-term demand forecasting, and bottleneck detection."""

from typing import Any

from agents.providers import LLMProvider, MockProvider
from agents.schemas import AgentOutput, ToolCallRecord
from agents.tools.registry import ToolRegistry


class SurgeAgent:
    name = "SurgeAgent"

    def __init__(self, registry: ToolRegistry, provider: LLMProvider | None = None) -> None:
        self.registry = registry
        self.provider = provider or MockProvider()

    def run(self, prompt: str, context: dict[str, Any] | None = None) -> AgentOutput:
        ctx = context or {}
        tool_records: list[ToolCallRecord] = []

        history, r1 = self.registry.invoke(self.name, "get_resource_history")
        tool_records.append(r1)

        horizon = int(ctx.get("horizon_hours", 24))
        forecast, r2 = self.registry.invoke(self.name, "forecast_resource_demand", horizon_hours=horizon)
        tool_records.append(r2)

        bottlenecks, r3 = self.registry.invoke(self.name, "detect_bottlenecks")
        tool_records.append(r3)

        warnings: list[str] = list(bottlenecks.get("bottlenecks", []))
        if forecast.get("surge_risk"):
            warnings.append(
                f"Projected {horizon}h occupancy {forecast['projected_utilization_pct']}% exceeds 85% surge threshold."
            )

        summary = (
            f"Forecast ({horizon}h): current {forecast['current_utilization_pct']}% -> "
            f"projected {forecast['projected_utilization_pct']}% (surge_risk={forecast['surge_risk']}). "
            f"Bottlenecks: {bottlenecks['count']}."
        )
        explanation = self.provider.generate_explanation(prompt, {"summary": summary, "warnings": warnings})

        return AgentOutput(
            agent_name=self.name,
            status="COMPLETED",
            summary=explanation.text,
            data={
                "history": history,
                "forecast": forecast,
                "bottlenecks": bottlenecks,
                "warnings": warnings,
                "limitations": "Short-term linear projection; not a guaranteed clinical outcome.",
            },
            tool_calls=tool_records,
            handoff_to="AlertRoutingAgent" if warnings else None,
        )
