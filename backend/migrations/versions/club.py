from alembic import op

revision = "021"
down_revision = "020"


def upgrade():
    # agent: a reseller's standing discount in percent; spun: the last turn of the wheel.
    op.execute("ALTER TABLE member ADD COLUMN agent integer NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE member ADD COLUMN spun bigint NOT NULL DEFAULT 0")
    op.execute("""CREATE TABLE ticket(id text PRIMARY KEY,uid text NOT NULL REFERENCES member,topic text NOT NULL,
        state text NOT NULL CHECK(state IN ('open','answered','closed')),stars integer NOT NULL DEFAULT 0,
        created bigint NOT NULL,updated bigint NOT NULL)""")
    op.execute("CREATE INDEX ticket_owner ON ticket(uid,updated)")
    op.execute("""CREATE TABLE ticket_line(id text PRIMARY KEY,ticket text NOT NULL REFERENCES ticket,
        mine integer NOT NULL,body text NOT NULL,created bigint NOT NULL)""")
    op.execute("CREATE INDEX ticket_thread ON ticket_line(ticket,created)")
