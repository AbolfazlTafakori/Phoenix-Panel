from alembic import op

revision = "020"
down_revision = "019"


def upgrade():
    # inviter: who brought this member; trial: when the free trial was taken.
    # offer: a personal discount in percent, good for one purchase in its time.
    for column in ("inviter text", "trial bigint", "offer integer NOT NULL DEFAULT 0",
                   "offer_from bigint NOT NULL DEFAULT 0", "offer_until bigint NOT NULL DEFAULT 0"):
        op.execute("ALTER TABLE member ADD COLUMN " + column)
    op.execute("ALTER TABLE service ADD COLUMN autorenew integer NOT NULL DEFAULT 0")
