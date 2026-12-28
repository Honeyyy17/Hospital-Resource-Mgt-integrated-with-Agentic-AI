"""Consumer 5: Analytics Service — persists operational event history into TimescaleDB."""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "packages" / "shared"))

from sqlalchemy import create_engine, text  # noqa: E402

from mediflow_shared.config import KAFKA_TOPICS  # noqa: E402
from mediflow_shared.consumer import IdempotentConsumer  # noqa: E402
from mediflow_shared.events import EventEnvelope  # noqa: E402
from mediflow_shared.kafka import EventBus  # noqa: E402

_DDL = """
CREATE TABLE IF NOT EXISTS operational_events (
    event_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL
);
"""


def handle_analytics_event(envelope: EventEnvelope, _bus: EventBus) -> None:
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        return
    engine = create_engine(db_url, pool_pre_ping=True)
    with engine.begin() as conn:
        conn.execute(text(_DDL))
        conn.execute(
            text(
                "INSERT INTO operational_events (event_id, event_type, aggregate_id, occurred_at, payload) "
                "VALUES (:eid, :etype, :agg, :ts, CAST(:payload AS JSONB))"
            ),
            {
                "eid": str(envelope.event_id),
                "etype": envelope.event_type,
                "agg": envelope.aggregate_id,
                "ts": envelope.timestamp,
                "payload": json.dumps(envelope.payload, default=str),
            },
        )


if __name__ == "__main__":
    IdempotentConsumer(
        service_name="analytics-service",
        topics=list(KAFKA_TOPICS),
        group_id="mediflow-analytics-service",
        handler=handle_analytics_event,
    ).run_forever()
