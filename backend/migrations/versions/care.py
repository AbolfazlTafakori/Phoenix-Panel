from alembic import op

revision = "024"
down_revision = "023"


def upgrade():
    # halted: the customer paused it, so the customer may go on; rescued: its one extra help is spent.
    op.execute("ALTER TABLE service ADD COLUMN halted integer NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE service ADD COLUMN rescued integer NOT NULL DEFAULT 0")
