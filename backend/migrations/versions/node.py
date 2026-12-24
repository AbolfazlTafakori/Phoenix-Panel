from alembic import op

revision = "027"
down_revision = "026"


def upgrade():
    # What the owner has said about each server of a panel. One without a row here is open to all.
    op.execute("""CREATE TABLE node(id text PRIMARY KEY, panel text NOT NULL REFERENCES wui_panel(id), tunnel integer NOT NULL,
               title text NOT NULL, live integer NOT NULL DEFAULT 1, name text NOT NULL DEFAULT '', sells integer NOT NULL DEFAULT 1,
               renews integer NOT NULL DEFAULT 1, extends integer NOT NULL DEFAULT 1, who text NOT NULL DEFAULT '',
               cap integer NOT NULL DEFAULT 0, UNIQUE(panel,tunnel))""")
    op.execute("ALTER TABLE service ADD COLUMN place integer NOT NULL DEFAULT 0")  # the server its owner moved it to
    op.execute("ALTER TABLE member ADD COLUMN tester integer NOT NULL DEFAULT 0")  # 1: trials without end
