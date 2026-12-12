from alembic import op

revision = "004"
down_revision = "003"


def upgrade():
    op.execute("ALTER TABLE member ADD last_otp bigint DEFAULT -1")
    op.execute("CREATE TABLE imported(id text PRIMARY KEY,created bigint)")
