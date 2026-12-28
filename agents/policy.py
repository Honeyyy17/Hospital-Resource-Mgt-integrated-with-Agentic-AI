"""Deterministic operational policy engine for MediFlow's Six-Agent Network."""

from dataclasses import dataclass

from mediflow_shared.rbac import permissions_for


@dataclass(frozen=True)
class PolicyRule:
    action_type: str
    risk_category: str
    requires_approval: bool
    required_permission: str
    allowed_agents: frozenset[str]


POLICY_RULES: dict[str, PolicyRule] = {
    "triage.assess": PolicyRule(
        action_type="triage.assess",
        risk_category="LOW",
        requires_approval=False,
        required_permission="assessments.create_self",
        allowed_agents=frozenset({"TriageAgent"}),
    ),
    "booking.create": PolicyRule(
        action_type="booking.create",
        risk_category="MEDIUM",
        requires_approval=True,
        required_permission="approvals.review_clinical",
        allowed_agents=frozenset({"AppointmentAgent"}),
    ),
    "bed.assign": PolicyRule(
        action_type="bed.assign",
        risk_category="HIGH",
        requires_approval=True,
        required_permission="approvals.review_resource",
        allowed_agents=frozenset({"ResourceBrokerAgent"}),
    ),
    "bed.transfer": PolicyRule(
        action_type="bed.transfer",
        risk_category="HIGH",
        requires_approval=True,
        required_permission="approvals.review_resource",
        allowed_agents=frozenset({"ResourceBrokerAgent"}),
    ),
    "bed.status_update": PolicyRule(
        action_type="bed.status_update",
        risk_category="MEDIUM",
        requires_approval=True,
        required_permission="approvals.review_resource",
        allowed_agents=frozenset({"ResourceBrokerAgent"}),
    ),
    "oxygen.refill": PolicyRule(
        action_type="oxygen.refill",
        risk_category="HIGH",
        requires_approval=True,
        required_permission="approvals.review_resource",
        allowed_agents=frozenset({"ResourceBrokerAgent"}),
    ),
    "ventilator.assign": PolicyRule(
        action_type="ventilator.assign",
        risk_category="CRITICAL",
        requires_approval=True,
        required_permission="approvals.review_resource",
        allowed_agents=frozenset({"ResourceBrokerAgent"}),
    ),
    "ventilator.status_update": PolicyRule(
        action_type="ventilator.status_update",
        risk_category="HIGH",
        requires_approval=True,
        required_permission="approvals.review_resource",
        allowed_agents=frozenset({"ResourceBrokerAgent", "SurgeAgent"}),
    ),
    "alert.route": PolicyRule(
        action_type="alert.route",
        risk_category="MEDIUM",
        requires_approval=False,
        required_permission="alerts.read",
        allowed_agents=frozenset({"AlertRoutingAgent", "SurgeAgent", "SafetyAgent"}),
    ),
}


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    decision: str  # "ALLOW" | "REQUIRE_APPROVAL" | "DENY"
    risk_category: str
    requires_approval: bool
    required_permission: str | None
    reason: str


def evaluate_action_policy(
    *,
    action_type: str,
    requesting_agent: str,
    caller_role: str | None = None,
) -> PolicyDecision:
    rule = POLICY_RULES.get(action_type)
    if rule is None:
        return PolicyDecision(
            allowed=False,
            decision="DENY",
            risk_category="CRITICAL",
            requires_approval=True,
            required_permission=None,
            reason=f"Unknown or unapproved action_type '{action_type}'.",
        )

    if requesting_agent not in rule.allowed_agents:
        return PolicyDecision(
            allowed=False,
            decision="DENY",
            risk_category="CRITICAL",
            requires_approval=True,
            required_permission=rule.required_permission,
            reason=f"Agent '{requesting_agent}' is not permitted to propose '{action_type}'.",
        )

    if caller_role is not None:
        try:
            permissions_for(caller_role)
        except ValueError:
            return PolicyDecision(
                allowed=False,
                decision="DENY",
                risk_category=rule.risk_category,
                requires_approval=True,
                required_permission=rule.required_permission,
                reason=f"Unknown caller role '{caller_role}'.",
            )

    if rule.requires_approval:
        return PolicyDecision(
            allowed=True,
            decision="REQUIRE_APPROVAL",
            risk_category=rule.risk_category,
            requires_approval=True,
            required_permission=rule.required_permission,
            reason=f"Action '{action_type}' requires human approval ({rule.required_permission}).",
        )

    return PolicyDecision(
        allowed=True,
        decision="ALLOW",
        risk_category=rule.risk_category,
        requires_approval=False,
        required_permission=rule.required_permission,
        reason=f"Action '{action_type}' permitted under deterministic policy.",
    )


def verify_human_reviewer(
    *,
    reviewer_id: str | None,
    reviewer_role: str,
    action_type: str,
    requesting_agent: str,
) -> tuple[bool, str]:
    """Verify at approval/execution time that a human staff member is authorized."""
    if not reviewer_id:
        return False, "Human reviewer identity is required."
    agent_names = {
        "TriageAgent",
        "AppointmentAgent",
        "ResourceBrokerAgent",
        "SurgeAgent",
        "AlertRoutingAgent",
        "SafetyAgent",
        "Orchestrator",
        requesting_agent,
    }
    if reviewer_id in agent_names:
        return False, "An AI agent cannot approve its own or another agent's proposal."

    rule = POLICY_RULES.get(action_type)
    if rule is None:
        return False, f"Unknown action_type '{action_type}'."

    try:
        perms = permissions_for(reviewer_role)
    except ValueError as exc:
        return False, str(exc)

    if rule.required_permission not in perms:
        return False, f"Role '{reviewer_role}' lacks '{rule.required_permission}' permission."

    return True, "Authorized human reviewer verified."
