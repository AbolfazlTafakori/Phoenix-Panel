import os, secrets, base64


with os.fdopen(os.open(".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
    print("POSTGRES_PASSWORD=" + secrets.token_hex(32), file=f)
    print("PV_RUNTIME_PASSWORD=" + secrets.token_hex(32), file=f)
    for name in ("PV_KEY", "PV_BACKUP_KEY", "PV_BOT_KEY"):
        print(
            name + "=" + base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
            file=f,
        )
