# What the hosted demo may spend on the agents (ADR-040). Every paid call goes through Metered: its highest possible cost is set aside in the ledger first,
# and the call is refused if that would pass a limit. Afterwards the real cost replaces it. So a day's total cannot go over the limit, also with several
# visitors at once and after a restart (the ledger is a file on the volume).
#
#   DEMO_DAILY_USD (2)   DEMO_GUEST_DAILY_USD (1, one guest)   DEMO_MONTHLY_USD (10)      days and months are India's
#
# A call that broke off without an answer may have been billed: what was set aside for it stays counted.
import datetime, json, os, sqlite3, threading, time

from appraisal import agent as A

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
TRIES, WAITS = 3, (2, 6)

class LimitReached(RuntimeError):
    """A spending limit of the demo. The agent stops, as when the model cannot be reached, and people go on without it."""

def worst(kw: dict) -> float:
    """More than a call can cost: two characters a token for everything sent, all of it written to the cache, and every token of the answer used."""
    p = A.PRICE[kw["model"]]
    sent = len(json.dumps([kw.get("system"), kw.get("tools"), kw.get("messages")], default=lambda o: o.model_dump() if hasattr(o, "model_dump") else str(o)))
    return (sent / 2 * p["cache_write"] + kw["max_tokens"] * p["out"]) / 1e6

def used(resp) -> float:
    u = resp.usage
    n = lambda k: int(getattr(u, k, 0) or 0)
    return A.cost({"in": n("input_tokens"), "out": n("output_tokens"), "cache_write": n("cache_creation_input_tokens"), "cache_read": n("cache_read_input_tokens")}, resp.model if resp.model in A.PRICE else A.MODEL)

class Ledger:
    def __init__(self, path: str = ":memory:", env=os.environ, now=lambda: datetime.datetime.now(IST)):
        self.daily, self.guest, self.monthly = (float(env.get(k, d)) for k, d in (("DEMO_DAILY_USD", 2), ("DEMO_GUEST_DAILY_USD", 1), ("DEMO_MONTHLY_USD", 10)))
        if not all(0 <= x <= 100 for x in (self.daily, self.guest, self.monthly)):
            raise ValueError("a spending limit is an amount from 0 to 100 US dollars")
        self._now, self._lock = now, threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute("CREATE TABLE IF NOT EXISTS calls (n INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL, at TEXT NOT NULL, guest TEXT NOT NULL, usd REAL NOT NULL, done INTEGER NOT NULL)")
        self._db.commit()

    def _sum(self, day: str, guest: str | None = None) -> float:
        return self._db.execute("SELECT COALESCE(SUM(usd), 0) FROM calls WHERE day LIKE ? AND (? IS NULL OR guest = ?)", (day + "%", guest, guest)).fetchone()[0]

    def set_aside(self, guest: str, usd: float) -> int:
        with self._lock:
            at = self._now()
            day = at.date().isoformat()
            for spent, limit, what in ((self._sum(day), self.daily, "today's limit"), (self._sum(day, guest), self.guest, "this guest's limit for today"), (self._sum(day[:7]), self.monthly, "this month's limit")):
                if spent + usd > limit:
                    raise LimitReached(f"{what} of ${limit:.2f} for the live agents is used up")
            n = self._db.execute("INSERT INTO calls (day, at, guest, usd, done) VALUES (?, ?, ?, ?, 0)", (day, at.isoformat(timespec="seconds"), guest, usd)).lastrowid
            self._db.commit()
            return n

    def settle(self, n: int, usd: float) -> None:
        with self._lock:
            self._db.execute("UPDATE calls SET usd = ?, done = 1 WHERE n = ?", (usd, n))
            self._db.commit()

    def view(self, guest: str) -> dict:
        with self._lock:
            day = self._now().date().isoformat()
            return {"today": round(self._sum(day), 4), "daily_limit": self.daily, "yours_today": round(self._sum(day, guest), 4), "your_limit": self.guest,
                    "month": round(self._sum(day[:7]), 4), "monthly_limit": self.monthly}

class Metered:
    """An API client for the agents of one guest: client.messages.create, within the limits. `told` hears of each tool the model asks for."""
    def __init__(self, client, ledger: Ledger, guest: str, told=lambda system, block: None, sleep=time.sleep):
        self._client, self._ledger, self._guest, self._told, self._sleep = client, ledger, guest, told, sleep
        self.messages = self

    def create(self, **kw):
        import anthropic
        most = worst(kw)
        for i in range(TRIES):
            n = self._ledger.set_aside(self._guest, most)
            try:
                resp = self._client.messages.create(**kw)
            except anthropic.APIStatusError as e:          # refused by the API: not billed
                self._ledger.settle(n, 0)
                if i + 1 == TRIES or e.status_code != 429 and e.status_code < 500:
                    raise
                self._sleep(WAITS[i])
                continue
            self._ledger.settle(n, used(resp))
            for b in resp.content:
                if b.type == "tool_use":
                    self._told(kw.get("system"), b)
            return resp
