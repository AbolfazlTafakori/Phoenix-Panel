from alembic import op

revision = "025"
down_revision = "024"


def upgrade():
    for column in (
        "verified bigint NOT NULL DEFAULT 0",  # when Telegram itself gave us their number
        "line bigint NOT NULL DEFAULT 0",  # how much they may buy on credit
        "debt bigint NOT NULL DEFAULT 0",  # what of it is not paid back yet…
        "owes bigint NOT NULL DEFAULT 0",  # …and since when
        "daymax integer NOT NULL DEFAULT 0",  # purchases in one day; 0 is no limit
        "nocard integer NOT NULL DEFAULT 0",  # 1: is not shown the shop's bank card
        "percents text NOT NULL DEFAULT '{}'",  # a reseller's own discount, by section
        "prefix text NOT NULL DEFAULT ''",  # how the names of their configs begin
    ):
        op.execute("ALTER TABLE member ADD COLUMN " + column)
    op.execute("ALTER TABLE service ADD COLUMN moved bigint NOT NULL DEFAULT 0")  # when its server was last changed
    op.execute("ALTER TABLE service ADD COLUMN waits integer NOT NULL DEFAULT 0")  # days that begin with the first connection
