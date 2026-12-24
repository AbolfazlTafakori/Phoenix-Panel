from alembic import op

revision = "028"
down_revision = "027"


def upgrade():
    # The section the owner put a service in by hand; empty is the one of the plan it was bought with.
    op.execute("ALTER TABLE service ADD COLUMN type text NOT NULL DEFAULT ''")
