from alembic import op

revision = "016"
down_revision = "015"


def upgrade():
    # A plan may sell on several interfaces; `tunnel` stays as the first one for
    # back-compat, `tunnels` holds the full JSON list the customer is provisioned on.
    op.execute("ALTER TABLE wui_plan ADD COLUMN tunnels text")
