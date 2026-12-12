from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    for sql in """
    ALTER TABLE member ADD balance BIGINT NOT NULL DEFAULT 0 CHECK(balance>=0);
    CREATE TABLE resource(kind text,id text,body text NOT NULL,enabled integer NOT NULL,PRIMARY KEY(kind,id));
    CREATE TABLE service(id text PRIMARY KEY,uid text NOT NULL REFERENCES member,kind text NOT NULL,title text NOT NULL,
      credential text NOT NULL,ends bigint NOT NULL,capacity bigint NOT NULL CHECK(capacity>=0),
      used bigint NOT NULL DEFAULT 0 CHECK(used>=0),paused integer DEFAULT 0,label text DEFAULT '',mute integer DEFAULT 0);
    CREATE INDEX service_user ON service(uid,ends);
    CREATE TABLE sale(id text PRIMARY KEY,uid text NOT NULL REFERENCES member,requested text REFERENCES service,
      snapshot text NOT NULL,amount bigint NOT NULL CHECK(amount>=0),coupon text,expires bigint NOT NULL,
      method text NOT NULL,state text NOT NULL CHECK(state IN ('quoted','expired','pending_review','approved','rejected','revoked')),
      delivery text DEFAULT 'pending',service_id text REFERENCES service,created bigint NOT NULL,paid bigint,reason text,
      request_hash text NOT NULL,idem text NOT NULL,UNIQUE(uid,idem));
    CREATE UNIQUE INDEX reserved ON sale(amount) WHERE method='card' AND state IN ('quoted','pending_review') AND amount>0;
    CREATE INDEX sales_user ON sale(uid,created);
    CREATE INDEX sale_queue ON sale(state,expires);
    CREATE TABLE proof(sale_id text PRIMARY KEY REFERENCES sale,tracking text UNIQUE NOT NULL,last4 text,image bytea,checksum text UNIQUE);
    CREATE TABLE ledger(ref text PRIMARY KEY,uid text NOT NULL REFERENCES member,delta bigint NOT NULL,actor text REFERENCES member,reason text NOT NULL,created bigint NOT NULL);
    CREATE TABLE audit(id text PRIMARY KEY,actor text REFERENCES member,action text,subject text,created bigint);
    CREATE TABLE notice(id text PRIMARY KEY,uid text NOT NULL REFERENCES member,body text,created bigint,seen integer DEFAULT 0);
    CREATE INDEX inbox ON notice(uid,created);
    """.split(";"):
        if sql.strip():
            op.execute(
                sql.replace("image bytea", "image BLOB")
                if op.get_bind().dialect.name == "sqlite"
                else sql
            )
