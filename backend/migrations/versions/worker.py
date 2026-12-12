from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute("""CREATE TABLE jobs(id text PRIMARY KEY,kind text NOT NULL,body text NOT NULL,
        state text NOT NULL DEFAULT 'ready',due bigint NOT NULL,attempts integer DEFAULT 0,
        lease text,result text)""")
    op.execute("CREATE INDEX job_queue ON jobs(state,due)")
    op.execute("ALTER TABLE member ADD alerts integer DEFAULT 0")
    op.execute("ALTER TABLE sale ADD late integer DEFAULT 0")
    op.execute("DROP INDEX reserved")
    op.execute("""CREATE UNIQUE INDEX reserved ON sale(amount) WHERE method='card' AND
        state IN ('quoted','pending_review') AND amount>0 AND late=0""")
