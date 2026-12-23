"""Migrate and grant the local application role only its runtime permissions."""

import os
from pathlib import Path
from alembic import command
from alembic.config import Config
from psycopg import sql
from archive import tables
from database import engine


def migrate():
    command.upgrade(Config(str(Path(__file__).with_name("alembic.ini"))), "head")
    password = os.environ["PV_RUNTIME_PASSWORD"]
    with engine.begin() as conn:
        raw = conn.connection.driver_connection
        with raw.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname='phoenix_runtime'")
            if cur.fetchone() is None:
                cur.execute(
                    sql.SQL("CREATE ROLE phoenix_runtime LOGIN PASSWORD {}").format(
                        sql.Literal(password)
                    )
                )
            else:
                cur.execute(
                    sql.SQL("ALTER ROLE phoenix_runtime PASSWORD {}").format(
                        sql.Literal(password)
                    )
                )
            cur.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
            cur.execute("GRANT USAGE ON SCHEMA public TO phoenix_runtime")
            cur.execute(
                "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO phoenix_runtime"
            )
            cur.execute(
                "REVOKE INSERT, UPDATE, DELETE ON alembic_version FROM phoenix_runtime"
            )
            cur.execute("REVOKE UPDATE, DELETE ON ledger,audit FROM phoenix_runtime")
            # Restoring a backup replaces every table at once. That is the only way the
            # application may remove ledger or audit rows; it cannot alter a single one.
            cur.execute(sql.SQL("""CREATE OR REPLACE FUNCTION public.phoenix_wipe() RETURNS void
                LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp
                AS 'TRUNCATE {} CASCADE'""").format(sql.SQL(",").join(
                    sql.Identifier(t) for t in ("session", "pairing", "jobs", *tables))))
            cur.execute("REVOKE ALL ON FUNCTION public.phoenix_wipe() FROM PUBLIC")
            cur.execute("GRANT EXECUTE ON FUNCTION public.phoenix_wipe() TO phoenix_runtime")


if __name__ == "__main__":
    migrate()
