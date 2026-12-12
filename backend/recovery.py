"""Local console only. Reset an existing account and invalidate its sessions."""

from getpass import getpass
from access import conn, Credentials, hasher
from shop import audit, check, lock


def reset(username, password):
    data = Credentials(username=username, password=password)
    hashed = hasher.hash(data.password)
    with conn(True) as c:
        row = c.execute(
            "SELECT id FROM member WHERE username=?" + lock, (data.username.lower(),)
        ).fetchone()
        check(row, "حساب پیدا نشد.")
        uid = row["id"]
        c.execute(
            "UPDATE member SET password=?,peer=NULL,bot=NULL,linkedAt=NULL,alerts=0 WHERE id=?",
            (hashed, uid),
        )
        c.execute("DELETE FROM session WHERE uid=?", (uid,))
        audit(c, None, "local-password-reset", uid)


if __name__ == "__main__":
    name = input("نام کاربری حساب موجود ").strip()
    password = getpass("رمز تازه با حداقل 12 نویسه ")
    if password != getpass("تکرار رمز "):
        raise SystemExit("رمزها برابر نیستند.")
    reset(name, password)
    print("نشست‌ها و اتصال تلگرام باطل شدند.")
