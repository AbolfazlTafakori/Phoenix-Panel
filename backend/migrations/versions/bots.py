from alembic import op

revision = "007"
down_revision = "006"


def upgrade():
    op.execute("""CREATE TABLE bots(kind text PRIMARY KEY,identity text UNIQUE,username text,
        token text,owner_id text,group_id text,topic integer,hook_hash text UNIQUE,version text NOT NULL)""")
