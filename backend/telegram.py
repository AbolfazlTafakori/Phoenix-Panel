import re
from functools import cached_property, lru_cache
import httpx


class Unavailable(Exception):
    pass


class Refused(Unavailable):
    """Telegram read the message and would not take it; nothing was sent."""


@lru_cache(1)
def line():
    """One line to Telegram for the whole process: a new one costs several times the message itself."""
    return httpx.Client(timeout=15, trust_env=False, limits=httpx.Limits(max_connections=20, max_keepalive_connections=5, keepalive_expiry=60))


class Bot:
    def __init__(self, token, transport=None):
        if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]{20,}", token):
            raise Unavailable()
        self.token = token
        self.transport = transport

    @cached_property
    def http(self):
        return httpx.Client(timeout=15, transport=self.transport, trust_env=False) if self.transport else line()

    def call(self, method, **fields):
        files = fields.pop("files", None)
        try:
            response = self.http.post("https://api.telegram.org/bot" + self.token + "/" + method, data=fields, files=files)
            result = response.json()
            if response.status_code == 200 and result["ok"]:
                return result["result"]
            if response.status_code == 400:
                raise Refused("تلگرام این درخواست را نپذیرفت.")
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            pass
        raise Unavailable("ارتباط با تلگرام موفق نبود.")

    def download(self, file_id, limit=10_000_000):
        path = self.call("getFile", file_id=file_id).get("file_path") or ""
        try:
            with self.http.stream("GET", "https://api.telegram.org/file/bot" + self.token + "/" + path) as response:
                response.raise_for_status()
                data = b""
                for part in response.iter_bytes():
                    data += part
                    if len(data) > limit:
                        raise Unavailable("فایل بزرگ است.")
                return data
        except httpx.HTTPError:
            raise Unavailable("ارتباط با تلگرام موفق نبود.")

    def identify(self):
        info = self.call("getMe")
        if not info.get("is_bot") or not info.get("id"):
            raise Unavailable()
        return info

    def backup(self, other, group, topic, blob):
        from archive import read

        read(blob)
        if group >= 0 or (topic is not None and topic <= 0) or len(blob) > 49_000_000:
            raise Unavailable()
        me = self.identify()
        if me["id"] == other.identify()["id"]:
            raise Unavailable()
        self.destination(group, topic, me)
        return self.call(
            "sendDocument",
            chat_id=group,
            files={"document": ("archive.pv", blob)},
            **({"message_thread_id": topic} if topic else {}),
        )

    def destination(self, group, topic, me):
        chat = self.call("getChat", chat_id=group)
        if (
            chat.get("id") != group
            or chat.get("type") not in ("group", "supergroup")
            or chat.get("username")
        ):
            raise Unavailable()
        if topic and not chat.get("is_forum"):
            raise Unavailable()
        member = self.call("getChatMember", chat_id=group, user_id=me["id"])
        if member.get("status") not in ("administrator", "creator"):
            raise Unavailable()
