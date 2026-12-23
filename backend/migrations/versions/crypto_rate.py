from alembic import op

revision = "019"
down_revision = "018"


def upgrade():
    # The live toman price of one coin; `at` tells how old it is.
    op.execute("CREATE TABLE crypto_rate(symbol text PRIMARY KEY,price bigint NOT NULL,at bigint NOT NULL)")
