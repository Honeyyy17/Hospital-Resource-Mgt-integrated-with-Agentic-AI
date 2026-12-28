"""Initial schema.

Table definitions come from SQLAlchemy metadata so the migration cannot drift
from the models. PostgreSQL-only objects below enforce two rules the ORM
cannot express portably: one active booking per doctor slot, and append-only
audit logs. Later migrations must be explicit revisions, not another create_all.
"""

from alembic import op

from database.models import Base

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)
    if bind.dialect.name != "postgresql":
        return
    op.execute(
        """
        CREATE UNIQUE INDEX uq_active_doctor_slot
        ON appointments (doctor_id, starts_at)
        WHERE status IN ('REQUESTED', 'CONFIRMED')
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION mediflow_reject_audit_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            RAISE EXCEPTION 'audit_logs is append-only';
        END;
        $$;
        """
    )
    op.execute(
        """
        CREATE TRIGGER audit_logs_append_only
        BEFORE UPDATE OR DELETE ON audit_logs
        FOR EACH ROW
        EXECUTE FUNCTION mediflow_reject_audit_mutation();
        """
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS audit_logs_append_only ON audit_logs")
        op.execute("DROP FUNCTION IF EXISTS mediflow_reject_audit_mutation()")
        op.execute("DROP INDEX IF EXISTS uq_active_doctor_slot")
    Base.metadata.drop_all(bind=bind)
