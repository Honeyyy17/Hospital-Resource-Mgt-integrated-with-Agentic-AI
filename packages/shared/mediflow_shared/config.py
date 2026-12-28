"""Cross-service constants.

Business decisions that more than one process must share live here.
Service-specific environment variables stay in that service's settings.
"""

SCHEMA_VERSION = "1.0"

CLINICAL_AGENT = "ClinicalAgent"
RESOURCE_AGENT = "ResourceAgent"
SAFETY_AGENT = "SafetyAgent"
ORCHESTRATOR = "Orchestrator"


PROPOSING_AGENTS = (CLINICAL_AGENT, RESOURCE_AGENT, SAFETY_AGENT)
TRACE_ACTORS = (*PROPOSING_AGENTS, ORCHESTRATOR)

KAFKA_TOPICS = (
    "booking.created",
    "triage.scored",
    "slot.updated",
    "bed.updated",
    "oxygen.updated",
    "ventilator.updated",
    "resource.alert",
    "agent.traces",
    "approval.updated",
    "notification.created",
)


SLOT_LOCK_TTL_SECONDS = 30
SLOT_LOCK_PREFIX = "slot-lock"
