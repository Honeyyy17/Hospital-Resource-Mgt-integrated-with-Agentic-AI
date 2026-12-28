"""Agent 6: SafetyAgent — independent deterministic safety gate, approval requests, and audit."""

from typing import Any

from agents.providers import LLMProvider, MockProvider
from agents.schemas import AgentOutput, ProposedAction, ToolCallRecord
from agents.tools.registry import ToolRegistry


class SafetyAgent:
    name = "SafetyAgent"

    def __init__(self, registry: ToolRegistry, provider: LLMProvider | None = None) -> None:
        self.registry = registry
        self.provider = provider or MockProvider()

    def run(
        self,
        *,
        proposal: ProposedAction | None,
        trace_id: str,
        caller_role: str | None = None,
        caller_id: str | None = None,
    ) -> AgentOutput:
        tool_records: list[ToolCallRecord] = []
        approval_id: str | None = None
        policy_decision: dict[str, Any] = {
            "allowed": True,
            "decision": "ALLOW",
            "reason": "Read-only advisory workflow; no state mutation proposed.",
        }

        if proposal is not None:
            val_res, r1 = self.registry.invoke(
                self.name,
                "validate_action",
                action_type=proposal.action_type,
                requesting_agent=proposal.requesting_agent,
            )
            tool_records.append(r1)

            policy_decision, r2 = self.registry.invoke(
                self.name,
                "evaluate_policy",
                action_type=proposal.action_type,
                requesting_agent=proposal.requesting_agent,
                caller_role=caller_role,
            )
            tool_records.append(r2)

            if not policy_decision["allowed"]:
                _, r_aud = self.registry.invoke(
                    self.name,
                    "record_audit_event",
                    actor_id=caller_id,
                    actor_type="AGENT",
                    action="safety.policy_denied",
                    entity_type="proposal",
                    entity_id=proposal.reference,
                    details={"action_type": proposal.action_type, "reason": policy_decision["reason"]},
                )
                tool_records.append(r_aud)
                return AgentOutput(
                    agent_name=self.name,
                    status="REJECTED",
                    summary=f"Proposal blocked by policy: {policy_decision['reason']}",
                    data={"policy": policy_decision, "validation": val_res},
                    tool_calls=tool_records,
                )

            if policy_decision["requires_approval"]:
                appr, r3 = self.registry.invoke(
                    self.name,
                    "create_approval_request",
                    action_type=proposal.action_type,
                    requesting_agent=proposal.requesting_agent,
                    reference=proposal.reference,
                    reason=proposal.reason,
                    supporting_facts=proposal.supporting_facts,
                    risk_category=policy_decision["risk_category"],
                    trace_id=trace_id,
                    idempotency_key=proposal.idempotency_key,
                )
                tool_records.append(r3)
                approval_id = appr["approval_id"]

                _, r_aud = self.registry.invoke(
                    self.name,
                    "record_audit_event",
                    actor_id=caller_id,
                    actor_type="AGENT",
                    action="approval.requested",
                    entity_type="approval_request",
                    entity_id=approval_id,
                    details={"action_type": proposal.action_type, "agent": proposal.requesting_agent},
                )
                tool_records.append(r_aud)

                return AgentOutput(
                    agent_name=self.name,
                    status="PENDING_APPROVAL",
                    summary=f"Approval request {approval_id} created for {proposal.action_type} ({policy_decision['risk_category']}).",
                    data={"policy": policy_decision, "approval_id": approval_id},
                    tool_calls=tool_records,
                )

        return AgentOutput(
            agent_name=self.name,
            status="COMPLETED",
            summary=policy_decision["reason"],
            data={"policy": policy_decision, "approval_id": approval_id},
            tool_calls=tool_records,
        )
