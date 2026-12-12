"""Read-only assessment or explicit import of the previous online membership database."""

import argparse, sqlite3, hashlib, time, re
from pathlib import Path
from database import conn


def migrate(path, apply=False):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        rows = [dict(row) for row in db.execute("SELECT * FROM member ORDER BY id")]
    finally:
        db.close()
    marker = hashlib.sha256(repr(rows).encode()).hexdigest()
    if (
        len({u["username"].lower() for u in rows}) != len(rows)
        or sum(u["role"] == "admin" for u in rows) > 1
    ):
        raise ValueError("تعارض نام یا مالک")
    for u in rows:
        if not (
            0 < u["registered"] < 10**10
            and re.fullmatch("[a-f0-9]{64}", u["password"])
            and re.fullmatch("[a-f0-9]{32}", u["salt"])
        ):
            raise ValueError("زمان یا قالب رمز نامعتبر است.")
    with conn(True) as c:
        if c.execute("SELECT id FROM imported WHERE id=?", (marker,)).fetchone():
            return 0
        if c.execute("SELECT id FROM member LIMIT 1").fetchone():
            raise ValueError("مقصد خالی نیست.")
        if apply:
            for u in rows:
                u["username"] = u["username"].lower()
                keys = "id username fullName phone handle salt password role status registered".split()
                c.execute(
                    "INSERT INTO member("
                    + ",".join(keys)
                    + ") VALUES(?,?,?,?,?,?,?,?,?,?)",
                    tuple(u[k] for k in keys),
                )
            c.execute("INSERT INTO imported VALUES(?,?)", (marker, int(time.time())))
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    print(migrate(args.source, args.apply))
