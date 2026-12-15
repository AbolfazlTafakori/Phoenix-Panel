from alembic import op

revision = "015"
down_revision = "014"


def upgrade():
    # Tutorial videos/images uploaded by the owner. Included in the logical
    # backup (see archive.tables) so a migration carries them along.
    sql = ("CREATE TABLE media(id text PRIMARY KEY,mime text NOT NULL,"
           "bytes bytea NOT NULL,created bigint NOT NULL);")
    if op.get_bind().dialect.name == "sqlite":
        sql = sql.replace("bytes bytea", "bytes BLOB")
    op.execute(sql)
