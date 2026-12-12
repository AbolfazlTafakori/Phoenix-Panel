from alembic import op

revision = "008"
down_revision = "007"


def upgrade():
    op.execute("ALTER TABLE sale ADD private_note text DEFAULT ''")
    op.execute("ALTER TABLE sale ADD review_required integer NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE sale ADD refunded bigint NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE sale ADD unique_price integer NOT NULL DEFAULT 1")
    op.execute("DROP INDEX reserved")
    op.execute("""CREATE UNIQUE INDEX reserved ON sale(amount) WHERE method='card' AND
        state IN ('quoted','pending_review') AND amount>0 AND late=0 AND unique_price=1""")
    op.execute("""CREATE TABLE entitlement(sale_id text PRIMARY KEY REFERENCES sale,service_id text NOT NULL REFERENCES service,
        previous_end bigint,previous_capacity bigint,after_end bigint NOT NULL,after_capacity bigint NOT NULL,
        delivered bigint NOT NULL,revoked bigint)""")
    op.execute("CREATE INDEX entitlement_service ON entitlement(service_id,delivered)")
