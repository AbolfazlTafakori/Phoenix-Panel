from alembic import op

revision = "009"
down_revision = "008"


def upgrade():
    op.execute("""CREATE TABLE owner_check(session_key text PRIMARY KEY REFERENCES session(key) ON DELETE CASCADE,
                verified bigint NOT NULL)""")
