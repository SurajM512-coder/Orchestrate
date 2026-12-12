"""Gemini client for a free key: every reply is saved and replayed, and calls stop before the daily limit."""
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
# Free-tier limits read from AI Studio on 2026-12-12: (requests per minute, requests per day).
LIMITS = {"gemini-3.5-flash-lite": (15, 500), "gemini-3.1-flash-lite": (15, 500), "gemini-3.8-flash": (5, 20),
          "gemini-4-hydrogen": (5, 20), "gemini-3.6-flash": (5, 20)}
SAFETY = 0.9
RETRY_WAITS = (10, 60, 180)


class BudgetSpent(RuntimeError):
    """No call was made: the model is at its daily allowance."""


class BadReply(RuntimeError):
    """The model gave no usable content, or the run is offline and nothing was saved."""


def api_key():
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    env = HERE.parent / ".env"
    for line in env.read_text(encoding="utf-8").splitlines() if env.exists() else ():
        name, _, value = line.partition("=")
        if name.strip() == "GEMINI_API_KEY" and value.strip():
            return value.strip().strip("\"'")
    raise SystemExit("Set GEMINI_API_KEY in .env, or run with --offline to replay saved replies.")


def _post(model, body):
    req = urllib.request.Request(URL.format(model), json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "x-goog-api-key": api_key()})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)


class Gemini:
    def __init__(self, model, offline=False, store=HERE / "replies", post=_post, sleep=time.sleep):
        self.model, self.offline, self.store, self.post, self.sleep = model, offline, Path(store), post, sleep
        self.used = []  # usage of every reply this run relied on, saved or fresh
        self._last = 0.0

    def _count(self):
        """Requests per model per quota day. The quota day turns over at midnight Pacific."""
        path = self.store / "quota.json"
        days = json.loads(path.read_text()) if path.exists() else {}
        return path, days, f"{datetime.now(ZoneInfo('America/Los_Angeles')):%Y-%m-%d}/{self.model}"

    def remaining(self):
        _, days, today = self._count()
        return int(LIMITS[self.model][1] * SAFETY) - days.get(today, 0)

    def _spend(self):
        if self.remaining() <= 0:
            raise BudgetSpent(f"{self.model}: daily allowance reached")
        self.sleep(max(0, self._last + 60 / LIMITS[self.model][0] - time.monotonic()))
        self._last = time.monotonic()
        # Counted before sending, because a failed request can still use up quota.
        path, days, today = self._count()
        days[today] = days.get(today, 0) + 1
        path.write_text(json.dumps(days, indent=1))

    def generate(self, body):
        """Return the model's content. The same request is never paid for twice."""
        name = hashlib.sha256(json.dumps([self.model, body], sort_keys=True).encode()).hexdigest()[:24]
        path = self.store / f"{name}.json"
        saved = path.exists()
        if saved:
            reply = json.loads(path.read_text(encoding="utf-8"))
        elif self.offline:
            raise BadReply("offline run and this request has no saved reply")
        else:
            self.store.mkdir(parents=True, exist_ok=True)
            reply = self._send(body)
        candidate = (reply.get("candidates") or [{}])[0]
        content, ended = candidate.get("content") or {}, candidate.get("finishReason", "STOP")
        if not content.get("parts") or ended != "STOP":  # never save a cut-off reply, it would be replayed forever
            raise BadReply(f"unusable reply, finish reason {ended}")
        if not saved:
            path.write_text(json.dumps(reply, ensure_ascii=False), encoding="utf-8")
        usage = reply.get("usageMetadata", {})
        self.used.append({"model": self.model, "input": usage.get("promptTokenCount", 0), "replayed": saved,
                          "output": usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)})
        return content

    def _spend_back(self):
        path, days, today = self._count()
        path.write_text(json.dumps(days | {today: max(0, days.get(today, 0) - 1)}, indent=1))

    def _send(self, body):
        for wait in (*RETRY_WAITS, None):
            self._spend()
            try:
                return self.post(self.model, body)
            except urllib.error.HTTPError as e:
                text = e.read().decode(errors="replace")[:600]
                if "PerDay" in text:
                    raise BudgetSpent(f"{self.model}: Google reports the daily limit is reached") from None
                if e.code >= 500:  # an overloaded server answered nothing; the 10% margin covers it if Google counts it anyway
                    self._spend_back()
                if e.code == 400 and "API key" not in text:  # this request is at fault, so the run must not wait on it
                    raise BadReply(f"Gemini HTTP 400: {text}") from None
                if e.code not in (429, 500, 502, 503, 504) or wait is None:
                    raise RuntimeError(f"Gemini HTTP {e.code}: {text}") from None
            except (urllib.error.URLError, TimeoutError) as e:
                if wait is None:
                    raise RuntimeError(f"Gemini unreachable: {e}") from None
            self.sleep(wait)
