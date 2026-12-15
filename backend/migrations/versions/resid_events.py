from alembic import op

revision = "017"
down_revision = "016"


def upgrade():
    # De-duplicates Resid gateway webhook deliveries (X-Resid-Delivery-Id). Transient,
    # so it stays out of the logical backup (see archive.tables).
    op.execute("CREATE TABLE resid_event(delivery_id text PRIMARY KEY, created bigint NOT NULL)")
