"""Consumer 1: Booking Service — consumes booking.created and records idempotent audit trail."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "packages" / "shared"))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from database.models import AuditLog  # noqa: E402
from mediflow_shared.consumer import IdempotentConsumer  # noqa: E402
from mediflow_shared.events import EventEnvelope  # noqa: E402
from mediflow_shared.kafka import EventBus  # noqa: E402


def handle_booking_created(envelope: EventEnvelope, _bus: EventBus) -> None:
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        return
    engine = create_engine(db_url, pool_pre_ping=True)
    with Session(engine) as db:
        db.add(
            AuditLog(
                actor_id=envelope.actor_id,
                actor_type="CONSUMER",
                action="consumer.booking_created_processed",
                entity_type="appointment",
                entity_id=envelope.aggregate_id,
                details={"event_id": str(envelope.event_id), "booking_code": envelope.payload.get("booking_code")},
            )
        )
        db.commit()


if __name__ == "__main__":
    IdempotentConsumer(
        service_name="booking-service",
        topics=["booking.created"],
        group_id="mediflow-booking-service",
        handler=handle_booking_created,
    ).run_forever()
