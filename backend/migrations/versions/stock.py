from alembic import op

revision = "006"
down_revision = "005"


def upgrade():
    op.execute("""CREATE TABLE stock(id text PRIMARY KEY,plan text NOT NULL,credential text NOT NULL,
        fingerprint text NOT NULL UNIQUE,allocated text UNIQUE REFERENCES sale,created bigint NOT NULL)""")
    op.execute(
        "CREATE INDEX stock_ready ON stock(plan,created) WHERE allocated IS NULL"
    )
    op.execute("ALTER TABLE service ADD archived integer NOT NULL DEFAULT 0")
