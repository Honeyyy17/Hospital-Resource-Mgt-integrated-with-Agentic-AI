"""Pydantic v2 schemas for agent inputs, tool calls, proposals, and traces."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ToolCallRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    success: bool = True
    result_summary: str = ""
    error: str | None = None


class ProposedAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_type: str
    requesting_agent: str
    reference: str = ""
    reason: str
    supporting_facts: dict[str, Any] = Field(default_factory=dict)
    risk_category: str = "MEDIUM"
    requires_approval: bool = True
    idempotency_key: str | None = None


class AgentOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_name: str
    status: str = "COMPLETED"
    summary: str
    data: dict[str, Any] = Field(default_factory=dict)
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    proposed_action: ProposedAction | None = None
    handoff_to: str | None = None


class OrchestratorResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trace_id: str
    request_id: str
    intent: str
    routed_agents: list[str]
    handoffs: list[str] = Field(default_factory=list)
    final_status: str
    summary: str
    agent_outputs: dict[str, AgentOutput] = Field(default_factory=dict)
    approval_id: UUID | None = None
    policy_result: str | None = None
    emergency_guidance: bool = False
    latency_ms: float = 0.0
