"""Consumer 2: Triage Engine — consumes booking.created, applies shared deterministic triage, publishes triage.scored."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "packages" / "shared"))

from mediflow_shared.consumer import IdempotentConsumer  # noqa: E402
from mediflow_shared.events import EventEnvelope  # noqa: E402
from mediflow_shared.kafka import EventBus  # noqa: E402
from mediflow_shared.triage import score_symptoms  # noqa: E402


def handle_booking_for_triage(envelope: EventEnvelope, bus: EventBus) -> None:
    reason = str(envelope.payload.get("reason") or "Outpatient consultation")
    result = score_symptoms(reason)
    bus.publish(
        topic="triage.scored",
        aggregate_id=envelope.aggregate_id,
        actor_id="triage-engine",
        correlation_id=envelope.correlation_id,
        payload={
            "booking_id": envelope.aggregate_id,
            "acuity_score": result["acuity_score"],
            "level": result["level"],
            "emergency_guidance": result["emergency_guidance"],
        },
    )


if __name__ == "__main__":
    IdempotentConsumer(
        service_name="triage-engine",
        topics=["booking.created"],
        group_id="mediflow-triage-engine",
        handler=handle_booking_for_triage,
    ).run_forever()
