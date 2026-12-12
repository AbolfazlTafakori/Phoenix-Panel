from alembic import op

revision = "010"
down_revision = "009"


def upgrade():
    op.execute("""CREATE TABLE provider_service(service_id text PRIMARY KEY REFERENCES service, provider text NOT NULL,
                external_id text NOT NULL, UNIQUE(provider,external_id))""")
