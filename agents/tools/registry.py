"""Typed tool registry enforcing strict per-agent allowlists across the 6-agent network."""

from collections.abc import Callable
from typing import Any

from agents.schemas import ToolCallRecord


class UnauthorizedToolError(PermissionError):
    """Raised when an agent attempts to invoke a tool outside its allowlist."""


AGENT_TOOL_ALLOWLISTS: dict[str, frozenset[str]] = {
    "TriageAgent": frozenset(
        {
            "symptom_assessment",
            "patient_history_lookup",
            "guideline_retriever",
        }
    ),
    "AppointmentAgent": frozenset(
        {
            "search_doctors",
            "search_appointment_slots",
            "check_appointment_availability",
            "create_booking_proposal",
            "get_patient_appointments",
            "get_doctor_details",
        }
    ),
    "ResourceBrokerAgent": frozenset(
        {
            "get_bed_inventory",
            "get_ward_occupancy",
            "get_oxygen_inventory",
            "get_ventilator_inventory",
            "create_resource_proposal",
            "detect_resource_conflicts",
        }
    ),
    "SurgeAgent": frozenset(
        {
            "get_resource_history",
            "forecast_resource_demand",
            "detect_bottlenecks",
        }
    ),
    "AlertRoutingAgent": frozenset(
        {
            "staff_directory",
            "route_hospital_alert",
            "check_duplicate_alert",
            "escalate_alert",
        }
    ),
    "SafetyAgent": frozenset(
        {
            "validate_action",
            "check_user_permissions",
            "evaluate_policy",
            "create_approval_request",
            "record_audit_event",
            "execute_approved_action",
        }
    ),
}


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Callable[..., Any]] = {}

    def register(self, name: str, fn: Callable[..., Any]) -> None:
        self._tools[name] = fn

    def invoke(self, agent_name: str, tool_name: str, **kwargs: Any) -> tuple[Any, ToolCallRecord]:
        allowed = AGENT_TOOL_ALLOWLISTS.get(agent_name)
        if allowed is None or tool_name not in allowed:
            raise UnauthorizedToolError(
                f"Agent '{agent_name}' is not allowed to call tool '{tool_name}'."
            )
        fn = self._tools.get(tool_name)
        if fn is None:
            raise KeyError(f"Tool '{tool_name}' is not registered.")
        try:
            result = fn(**kwargs)
            summary = "ok" if isinstance(result, (dict, list)) else str(result)[:160]
            record = ToolCallRecord(
                tool_name=tool_name,
                arguments={k: str(v)[:120] for k, v in kwargs.items()},
                success=True,
                result_summary=summary,
            )
            return result, record
        except Exception as exc:
            raise
