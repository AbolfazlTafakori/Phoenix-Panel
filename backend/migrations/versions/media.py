from alembic import op

revision = "015"
down_revision = "014"


def upgrade():
    # Tutorial videos uploaded by the owner. Kept out of the logical backup on
    # purpose (see archive.tables): re-uploadable content, not account data.
    sql = ("CREATE TABLE media(id text PRIMARY KEY,mime text NOT NULL,"
           "bytes bytea NOT NULL,created bigint NOT NULL);")
    if op.get_bind().dialect.name == "sqlite":
        sql = sql.replace("bytes bytea", "bytes BLOB")
    op.execute(sql)
