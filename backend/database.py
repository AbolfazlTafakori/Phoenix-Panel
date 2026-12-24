import os
import time
from contextlib import contextmanager
from functools import lru_cache
from sqlalchemy import create_engine, exc, text, event, pool

url = os.getenv("DATABASE_URL")
if not url and os.getenv("PV_DB"):
    url = "sqlite:///" + os.environ["PV_DB"]
if not url:
    raise RuntimeError("DATABASE_URL تنظیم نشده است")
engine = create_engine(
    url,
    poolclass=pool.NullPool if not url.startswith("postgresql") else pool.QueuePool,
    hide_parameters=True,
)
pg = engine.dialect.name == "postgresql"


@event.listens_for(engine, "checkin")
def left(db, record):
    record.info["left"] = time.monotonic()


@event.listens_for(engine, "checkout")
def taken(db, record, _):
    """A line that has rested is tried before it is used; one just put down is as good as new."""
    if pg and time.monotonic() - record.info.get("left", time.monotonic()) > 20:
        try:
            db.driver_connection.execute("SELECT 1")
            db.rollback()
        except Exception:
            raise exc.DisconnectionError()


if not pg:

    @event.listens_for(engine, "connect")
    def foreign_keys(db, _):
        db.execute("PRAGMA foreign_keys=ON")


class Row(dict):
    def __getitem__(self, key):
        return (
            list(self.values())[key]
            if isinstance(key, int)
            else super().__getitem__(key)
        )


class Result:
    def __init__(self, result):
        self.result = result
        self.rowcount = result.rowcount

    def __iter__(self):
        return map(Row, self.result.mappings())

    def fetchone(self):
        return next(iter(self), None)


@lru_cache(2048)
def prepared(query):
    """(the statement, how many values it takes), worked out once for each query of ours."""
    query = query.replace("fullName", '"fullName"').replace("linkedAt", '"linkedAt"')
    parts = query.split("?")
    return text(parts[0] + "".join(f":p{i}" + part for i, part in enumerate(parts[1:]))), len(parts) - 1


READS = {"SELECT", "SAVEPOINT", "RELEASE"}


@lru_cache(2048)
def written(query):
    """The table a statement writes to; "" for one that only reads, None for all of them."""
    first, *rest = query.split(None, 4)
    if first.upper() in READS:
        return ""
    at = {"INSERT": 1, "UPDATE": 0, "DELETE": 1}.get(first.upper())
    return None if at is None else rest[at].split("(")[0].strip('"')


class Database:
    def __init__(self, connection):
        self.db = connection
        self.known = {}
        self.light = False

    def execute(self, query, values=()):
        statement, count = prepared(query)
        assert count == len(values)
        table = written(query)
        if table != "":
            self.known = {t: x for t, x in self.known.items() if t != table} if table else {}
            if self.light and table != "updates":
                self.light = False
                self.db.exec_driver_sql("SET LOCAL synchronous_commit=on")
        return Result(self.db.execute(statement, {f"p{i}": v for i, v in enumerate(values)}))

    def lightly(self):
        """Until something of worth is written, the end need not wait for the disk: looking at
        a page only leaves a mark that this press was answered."""
        if pg:
            self.db.exec_driver_sql("SET LOCAL synchronous_commit=off")
            self.light = True

    def once(self, table, name, make):
        """What `make` reads from this table, read once until the table is written to. One screen
        needs the settings a dozen times. The answer is shared: to change it, take a copy."""
        known = self.known.setdefault(table, {})
        if name not in known:
            known[name] = make()
        return known[name]


@contextmanager
def conn(write=False):
    with engine.begin() as db:
        if write and not pg:
            db.exec_driver_sql("BEGIN IMMEDIATE")
        yield Database(db)


class Bell:
    """Rings when a job is written, by any process. Without PostgreSQL it only sleeps."""

    def __init__(self):
        self.line = None

    def wait(self, seconds):
        """True as soon as there is a job, False when the time is up."""
        if not pg:
            time.sleep(min(seconds, 5))
            return True
        try:
            if self.line is None:
                self.line = engine.raw_connection()
                self.line.driver_connection.autocommit = True
                self.line.driver_connection.execute("LISTEN jobs")
                return True  # Something may have been written before we listened.
            return any(True for _ in self.line.driver_connection.notifies(timeout=seconds, stop_after=1))
        except Exception:
            # The database went away; look again soon, on a line of our own.
            if self.line is not None:
                self.line.invalidate()
                self.line = None
            time.sleep(min(seconds, 5))
            return True
