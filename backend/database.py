import os
from contextlib import contextmanager
from sqlalchemy import create_engine, text, event, pool

url = os.getenv("DATABASE_URL")
if not url and os.getenv("PV_DB"):
    url = "sqlite:///" + os.environ["PV_DB"]
if not url:
    raise RuntimeError("DATABASE_URL تنظیم نشده است")
engine = create_engine(
    url,
    poolclass=pool.NullPool if not url.startswith("postgresql") else pool.QueuePool,
    pool_pre_ping=True,
    hide_parameters=True,
)
pg = engine.dialect.name == "postgresql"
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


class Database:
    def __init__(self, connection):
        self.db = connection

    def execute(self, query, values=()):
        query = query.replace("fullName", '"fullName"').replace(
            "linkedAt", '"linkedAt"'
        )
        parts = query.split("?")
        assert len(parts) == len(values) + 1
        sql = parts[0] + "".join(f":p{i}" + part for i, part in enumerate(parts[1:]))
        return Result(
            self.db.execute(text(sql), {f"p{i}": v for i, v in enumerate(values)})
        )


@contextmanager
def conn(write=False):
    with engine.begin() as db:
        if write and not pg:
            db.exec_driver_sql("BEGIN IMMEDIATE")
        yield Database(db)
