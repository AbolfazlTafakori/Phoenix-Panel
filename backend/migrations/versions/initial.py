from alembic import op

revision = "001"
down_revision = None


def upgrade():
    for statement in """
        CREATE TABLE IF NOT EXISTS member(
          id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, "fullName" TEXT NOT NULL,
          phone TEXT NOT NULL, handle TEXT NOT NULL, salt TEXT NOT NULL, password TEXT NOT NULL,
          role TEXT NOT NULL CHECK(role in ('user','admin')),
          status TEXT NOT NULL CHECK(status in ('pending','approved','rejected')),
          registered INTEGER NOT NULL, peer TEXT UNIQUE, bot TEXT, "linkedAt" INTEGER,
          CHECK(peer IS NULL OR (status='approved' AND role='user')));
        CREATE UNIQUE INDEX IF NOT EXISTS single_owner ON member(role) WHERE role='admin';
        CREATE TABLE IF NOT EXISTS session(
          key TEXT PRIMARY KEY, uid TEXT REFERENCES member(id), expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS pairing(
          ticket TEXT PRIMARY KEY, uid TEXT UNIQUE REFERENCES member(id),
          sid TEXT REFERENCES session(key) ON DELETE CASCADE,
          bot TEXT NOT NULL, expires INTEGER NOT NULL, peer TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS rate(bucket TEXT PRIMARY KEY, hits INTEGER, until INTEGER);
        CREATE TABLE IF NOT EXISTS updates(id TEXT PRIMARY KEY, at INTEGER);
        """.split(";"):
        if statement.strip():
            op.execute(statement)
