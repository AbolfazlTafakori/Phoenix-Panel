from alembic import op

revision = "011"
down_revision = "010"


def upgrade():
    op.execute("""CREATE TABLE wui_panel(id text PRIMARY KEY, title text NOT NULL,
               base_url text NOT NULL, token text NOT NULL)""")
    op.execute("""CREATE TABLE wui_plan(plan text PRIMARY KEY, panel text NOT NULL
               REFERENCES wui_panel(id), tunnel integer NOT NULL)""")
