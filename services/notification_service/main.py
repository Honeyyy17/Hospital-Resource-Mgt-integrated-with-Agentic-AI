"""Consumer 4: Notification Service — consumes slot.updated, resource.alert, approval.updated."""

import os
import sys
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "packages" / "shared"))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from database.models import Notification  # noqa: E402
from mediflow_shared.consumer import IdempotentConsumer  # noqa: E402
from mediflow_shared.events import EventEnvelope  # noqa: E402
from mediflow_shared.kafka import EventBus  # noqa: E402


def handle_notification(envelope: EventEnvelope, bus: EventBus) -> None:
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        return
    engine = create_engine(db_url, pool_pre_ping=True)
    with Session(engine) as db:
        notif = Notification(
            recipient_type="STAFF_BROADCAST",
            recipient_id=UUID("00000000-0000-0000-0000-000000000000"),
            title=f"Event: {envelope.event_type}",
            body=f"Aggregate {envelope.aggregate_id}: {envelope.payload}",
            category=envelope.event_type.upper().replace(".", "_"),
        )
        db.add(notif)
        db.commit()
    bus.publish(
        topic="notification.created",
        aggregate_id=envelope.aggregate_id,
        actor_id="notification-service",
        correlation_id=envelope.correlation_id,
        payload={"source_event": envelope.event_type},
    )


if __name__ == "__main__":
    IdempotentConsumer(
        service_name="notification-service",
        topics=["slot.updated", "resource.alert", "approval.updated"],
        group_id="mediflow-notification-service",
        handler=handle_notification,
    ).run_forever()
