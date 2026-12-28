"""Consumer 3: Slot Manager — consumes booking.created & triage.scored, publishes slot.updated."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "packages" / "shared"))

from mediflow_shared.consumer import IdempotentConsumer  # noqa: E402
from mediflow_shared.events import EventEnvelope  # noqa: E402
from mediflow_shared.kafka import EventBus  # noqa: E402


def handle_slot_event(envelope: EventEnvelope, bus: EventBus) -> None:
    if envelope.event_type == "booking.created":
        bus.publish(
            topic="slot.updated",
            aggregate_id=str(envelope.payload.get("doctor_id") or envelope.aggregate_id),
            actor_id="slot-manager",
            correlation_id=envelope.correlation_id,
            payload={
                "booking_id": envelope.aggregate_id,
                "doctor_id": envelope.payload.get("doctor_id"),
                "starts_at": envelope.payload.get("starts_at"),
                "available": False,
            },
        )


if __name__ == "__main__":
    IdempotentConsumer(
        service_name="slot-manager",
        topics=["booking.created", "triage.scored"],
        group_id="mediflow-slot-manager",
        handler=handle_slot_event,
    ).run_forever()
