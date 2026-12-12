from alembic import op

revision = "005"
down_revision = "004"


def upgrade():
    op.execute(
        "CREATE TABLE compensation(id text PRIMARY KEY, actor text NOT NULL REFERENCES member, payload text NOT NULL, expires bigint NOT NULL, result text)"
    )
    op.execute("CREATE INDEX sale_paid ON sale(paid)")
    op.execute("CREATE INDEX member_queue ON member(status,registered)")
    op.execute("CREATE INDEX ledger_member ON ledger(uid,created)")
    op.execute("ALTER TABLE member ADD internal_note text DEFAULT ''")
