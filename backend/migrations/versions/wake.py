from alembic import op

revision = "023"
down_revision = "022"


def upgrade():
    if op.get_bind().dialect.name != "postgresql":
        return
    # The worker sleeps until a job is written, instead of looking for one every so often.
    op.execute("""CREATE FUNCTION wake_worker() RETURNS trigger LANGUAGE plpgsql AS
        $$BEGIN PERFORM pg_notify('jobs',''); RETURN NULL; END$$""")
    op.execute("CREATE TRIGGER job_written AFTER INSERT ON jobs FOR EACH STATEMENT EXECUTE FUNCTION wake_worker()")
