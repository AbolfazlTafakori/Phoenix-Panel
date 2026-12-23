"""Coins the shop can price and confirm by itself, read from public services.

Only the shop's public address is ever used. A transfer counts when it is final, came
to that address during the order, and is the order's own amount to the last digit.
"""
import base64
import re
import time
from decimal import Decimal
from urllib.parse import unquote
import httpx

USDT_TRON = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"
USDT_BSC = "0x55d398326f99059ff775485246999027b3197955"
USDT_TON = "0:B113A994B5024A16719F69139328EB759596C38A25F59028B146FECDC3621DFE"

# shown: the decimals a customer is asked for; the last ones tell orders apart.
# TON's own coin has been called Gram since 2026; the old TON price tickers are frozen.
COINS = {
    "usdt-tron": dict(title="تتر", symbol="USDT", network="TRC20", chain="tron", asset=USDT_TRON, decimals=6, shown=3),
    "usdt-bsc": dict(title="تتر", symbol="USDT", network="BEP20 (BSC)", chain="bsc", asset=USDT_BSC, decimals=18, shown=3),
    "usdt-ton": dict(title="تتر", symbol="USDT", network="TON", chain="ton", asset=USDT_TON, decimals=6, shown=3),
    "trx": dict(title="ترون", symbol="TRX", network="TRC20", chain="tron", asset="", decimals=6, shown=3),
    "bnb": dict(title="بی‌ان‌بی", symbol="BNB", network="BEP20 (BSC)", chain="bsc", asset="", decimals=18, shown=6),
    "gram": dict(title="گرام (تون‌کوین)", symbol="GRAM", network="TON", chain="ton", asset="", decimals=9, shown=3),
}


class Waiting(Exception):
    """Not to be decided yet: unseen, not final, or the service did not answer."""


class Mismatch(Exception):
    """The transaction is there, but it does not pay this order."""


# ---- addresses and transaction ids

def tron_hex(address):
    n = 0
    for ch in address:
        n = n * 58 + "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz".index(ch)
    import hashlib

    raw = n.to_bytes(25, "big")
    twice = hashlib.sha256(hashlib.sha256(raw[:21]).digest()).digest()
    if raw[21:] != twice[:4] or raw[0] != 0x41:
        raise ValueError
    return raw[1:21].hex()


def ton_raw(address):
    if re.fullmatch(r"0:[0-9a-fA-F]{64}", address):
        return address.upper()
    raw = base64.b64decode(address.replace("-", "+").replace("_", "/"), validate=True)
    crc = 0
    for byte in raw[:34]:
        crc ^= byte << 8
        for _ in range(8):
            crc = (crc << 1 ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    # Workchain 0, and not an address of the test network.
    if len(raw) != 36 or crc != int.from_bytes(raw[34:], "big") or raw[1] != 0 or raw[0] & 0x80:
        raise ValueError
    return "0:" + raw[2:34].hex().upper()


def account(chain, address):
    """The address in the form its chain's replies use; ValueError when it is no address."""
    if chain == "tron":
        return tron_hex(address)
    if chain == "ton":
        return ton_raw(address)
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", address) or int(address, 16) == 0:
        raise ValueError
    return address.lower()


def reference(coin, text):
    """The transaction id out of what a customer pastes, an explorer's link included; None if there is none."""
    text = unquote(text.strip())
    found = re.search(r"(?<![0-9a-fA-F])(?:0x)?([0-9a-fA-F]{64})(?![0-9a-fA-F])", text)
    chain = COINS[coin]["chain"]
    if found:
        return ("0x" if chain == "bsc" else "") + found[1].lower()
    if chain == "ton":
        found = re.search(r"(?<![A-Za-z0-9+_-])([A-Za-z0-9+/_-]{43})=?$", text)
        if found:
            return base64.b64decode(found[1].replace("-", "+").replace("_", "/") + "=").hex()
    return None


# ---- the networks

def ask(url, body=None, params=None):
    try:
        with httpx.Client(timeout=12, trust_env=False) as client:
            r = client.post(url, json=body) if body is not None else client.get(url, params=params)
            r.raise_for_status()
            return r.json()
    except (httpx.HTTPError, ValueError):
        raise Waiting("شبکه جواب نداد.")


def first(urls, body):
    """The answer of the first service that gives one."""
    for url in urls:
        try:
            return ask(url, body)
        except Waiting:
            pass
    raise Waiting("شبکه جواب نداد.")


TRANSFER = "ddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"


def paid_in(logs, contract, to):
    """Token units that reached `to`, from the logs of a Tron or BSC transaction."""
    clean = lambda x: x.lower().removeprefix("0x")
    return [int(log["data"], 16) for log in logs
            if clean(log["address"]) == clean(contract) and len(log["topics"]) == 3
            and clean(log["topics"][0]) == TRANSFER and clean(log["topics"][2])[-40:] == clean(to)]


# Each reader gives [(units, time, the transaction's own id)] for what reached `to`.

def tron(coin, to, txid):
    # walletsolidity knows only what can no longer be undone.
    node = ["https://api.trongrid.io/walletsolidity/", "https://tron-rpc.publicnode.com/walletsolidity/"]
    info = first([n + "gettransactioninfobyid" for n in node], {"value": txid})
    if not info.get("id"):
        raise Waiting("تراکنش هنوز در شبکه نهایی نشده یا پیدا نشد.")
    at = info["blockTimeStamp"] // 1000
    if coin["asset"]:
        if info.get("receipt", {}).get("result") != "SUCCESS":
            raise Mismatch("این تراکنش در شبکه ناموفق بوده است.")
        return [(n, at, txid) for n in paid_in(info.get("log", []), tron_hex(coin["asset"]), to)]
    tx = first([n + "gettransactionbyid" for n in node], {"value": txid})
    if not tx.get("txID"):
        raise Waiting("تراکنش هنوز در شبکه نهایی نشده یا پیدا نشد.")
    if tx["ret"][0].get("contractRet") != "SUCCESS":
        raise Mismatch("این تراکنش در شبکه ناموفق بوده است.")
    return [(x["parameter"]["value"]["amount"], at, txid) for x in tx["raw_data"]["contract"]
            if x["type"] == "TransferContract" and x["parameter"]["value"]["to_address"].lower() == "41" + to]


def bsc(coin, to, txid):
    nodes = ["https://bsc-dataseed.bnbchain.org", "https://bsc-rpc.publicnode.com", "https://bsc-dataseed1.defibit.io"]

    def rpc(method, *params):
        out = first(nodes, {"jsonrpc": "2.0", "id": 1, "method": method, "params": list(params)})
        if "result" not in out:
            raise Waiting("شبکه جواب نداد.")
        return out["result"]

    receipt = rpc("eth_getTransactionReceipt", txid)
    final = rpc("eth_getBlockByNumber", "finalized", False)
    if not receipt or not final or int(receipt["blockNumber"], 16) > int(final["number"], 16):
        raise Waiting("تراکنش هنوز در شبکه نهایی نشده یا پیدا نشد.")
    if receipt["status"] != "0x1":
        raise Mismatch("این تراکنش در شبکه ناموفق بوده است.")
    block = rpc("eth_getBlockByNumber", receipt["blockNumber"], False)
    if not block or block["hash"] != receipt["blockHash"]:
        raise Waiting("شبکه جواب نداد.")
    at = int(block["timestamp"], 16)
    if coin["asset"]:
        return [(n, at, txid) for n in paid_in(receipt["logs"], coin["asset"], to)]
    tx = rpc("eth_getTransactionByHash", txid)
    if not tx:
        raise Waiting("شبکه جواب نداد.")
    return [(int(tx["value"], 16), at, txid)] if (tx["to"] or "").lower() == to else []


def ton(coin, to, txid):
    api = "https://toncenter.com/api/v3/"
    hash = base64.b64encode(bytes.fromhex(txid)).decode()

    def get(path, **params):
        time.sleep(1.1)  # Without a key, one request a second.
        return ask(api + path, params=params)

    # Wallets show the hash of the transaction or of the message that began it.
    found = get("traces", limit=1, tx_hash=hash).get("traces") or get("traces", limit=1, msg_hash=hash).get("traces")
    if not found or found[0].get("is_incomplete"):
        raise Waiting("تراکنش هنوز در شبکه نهایی نشده یا پیدا نشد.")
    trace = found[0]
    if coin["asset"]:
        # The indexer has already told real USDT from a look-alike by its master contract.
        rows = [t for t in get("jetton/transfers", owner_address=to, direction="in", jetton_master=coin["asset"],
                               start_utime=trace["start_utime"] - 1, end_utime=trace["end_utime"] + 1,
                               limit=200).get("jetton_transfers", [])
                if t["trace_id"] == trace["trace_id"] and not t["transaction_aborted"]
                and t["jetton_master"].upper() == coin["asset"]]
        paid = [(int(t["amount"]), t["transaction_now"], t["transaction_hash"]) for t in rows]
    else:
        paid = [(int(t["in_msg"]["value"]), t["now"], t["hash"]) for t in trace["transactions"].values()
                if t["account"].upper() == to and (t.get("in_msg") or {}).get("source") and t["in_msg"].get("value")
                and not t["in_msg"].get("bounced") and not t["description"].get("aborted")]
    # Several hashes name one payment; its own transaction is what must be used once.
    return [(n, at, base64.b64decode(own).hex()) for n, at, own in paid]


READERS = {"tron": tron, "bsc": bsc, "ton": ton}


def confirm(name, address, txid, units, since, until):
    """The transaction's own id when it pays exactly `units` in the order's time; else raises."""
    coin = COINS[name]
    paid = READERS[coin["chain"]](coin, account(coin["chain"], address), txid)
    if not paid:
        raise Mismatch("در این تراکنش واریزی به کیف پول فروشگاه نیست.")
    if not any(since <= at <= until for _, at, _ in paid):
        raise Mismatch("زمان این تراکنش با سفارش نمی‌خواند.")
    due = int(Decimal(units).scaleb(coin["decimals"]))
    for n, at, own in paid:
        if n == due and since <= at <= until:
            return own
    got = (Decimal(max(paid)[0]).scaleb(-coin["decimals"])).normalize()
    raise Mismatch(f"مقدار واریز {got:f} است، ولی سفارش {units} بود.")


# ---- prices

def page(coin, txid):
    """The transaction on its network's public explorer."""
    return {"tron": "https://tronscan.org/#/transaction/", "bsc": "https://bscscan.com/tx/",
            "ton": "https://tonviewer.com/transaction/"}[COINS[coin]["chain"]] + txid


SYMBOLS = ("USDT", "TRX", "BNB", "GRAM")
FRESH = 900


def nobitex():
    stats = ask("https://apiv2.nobitex.ir/market/stats",
                params={"srcCurrency": ",".join(s.lower() for s in SYMBOLS), "dstCurrency": "rls"})["stats"]
    return {s: Decimal(stats[s.lower() + "-rls"]["bestBuy"]) / 10 for s in SYMBOLS
            if not stats.get(s.lower() + "-rls", {"isClosed": True})["isClosed"]}


def wallex():
    markets = ask("https://api.wallex.ir/v1/markets")["result"]["symbols"]
    prices = {s: markets.get(s + "TMN", {}).get("stats", {}).get("bidPrice", "-") for s in SYMBOLS}
    return {s: Decimal(p) for s, p in prices.items() if re.fullmatch(r"[0-9.]+", str(p))}


def prices():
    """{symbol: toman}; two exchanges that disagree give no price rather than a wrong one."""
    seen = []
    for source in (nobitex, wallex):
        try:
            seen.append(source())
        except (Waiting, KeyError, TypeError, ArithmeticError, AttributeError):
            pass
    out = {}
    for symbol in SYMBOLS:
        given = [s[symbol] for s in seen if s.get(symbol, 0) > 0]
        if given and max(given) <= min(given) * Decimal("1.05"):
            # The lower one: the shop must be able to sell the coin for the order's price.
            out[symbol] = int(min(given))
    return {k: v for k, v in out.items() if v > 0}


def keep(c, found, at):
    for symbol, price in found.items():
        c.execute("INSERT INTO crypto_rate VALUES(?,?,?) ON CONFLICT(symbol) DO UPDATE SET price=excluded.price,at=excluded.at",
                  (symbol, price, at))


def rate(c, wallet, at):
    """Tomans one coin of this wallet counts for; 0 while no fresh price is known."""
    if not wallet.get("coin") or not wallet.get("live"):
        return wallet.get("price", 0)
    row = c.execute("SELECT price,at FROM crypto_rate WHERE symbol=?", (COINS[wallet["coin"]]["symbol"],)).fetchone()
    if not row or at - row["at"] > FRESH:
        return 0
    return row["price"] * (100 - wallet.get("markup", 0)) // 100


asked = 0


def refresh():
    """From the worker, once a minute, while a wallet with a live price is on."""
    global asked
    from database import conn

    if time.time() - asked < 60:
        return
    import json

    with conn() as c:
        if not any(json.loads(r["body"]).get("live") for r in
                   c.execute("SELECT body FROM resource WHERE kind='crypto' AND enabled=1")):
            return
    asked = time.time()
    found = prices()
    with conn(True) as c:
        keep(c, found, int(time.time()))
