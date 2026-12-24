from alembic import op

revision = "026"
down_revision = "025"


def upgrade():
    # How the names of a reseller's configs end, as `prefix` is how they begin.
    op.execute("ALTER TABLE member ADD COLUMN suffix text NOT NULL DEFAULT ''")
