from alembic import op

revision = "022"
down_revision = "021"


def upgrade():
    # asked: when this member asked to resell (minus that, once turned down); 0 is never.
    op.execute("ALTER TABLE member ADD COLUMN asked bigint NOT NULL DEFAULT 0")
    # photo: Telegram's id of a picture sent with a line of a ticket.
    op.execute("ALTER TABLE ticket_line ADD COLUMN photo text")
