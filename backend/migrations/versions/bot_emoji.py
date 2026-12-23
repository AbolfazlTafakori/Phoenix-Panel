from alembic import op

revision = "018"
down_revision = "017"


def upgrade():
    # {emoji: custom emoji id}; filled only when Telegram lets this bot use them.
    op.execute("ALTER TABLE bots ADD COLUMN emoji text")
