"""Pins the free-tier bar-window truncation fix (VERSION 1.6.12).

Run: TRADER_HOME=/opt/data/profiles/trader python3 tests/test_bars_window.py

The defect (found 2026-12-14): with `start` set, the free IEX tier returns bars
ASCENDING and truncates to the FIRST `limit` bars of the window. r_telemetry and
yolo_run both asked for 60 daily bars over a 122-day window, so they got the
OLDEST 60 — an ATR measured ~25 sessions BEFORE the trade. trades.stop_atr read
1.94 ATR for a sleeve whose stop is designed at 1.5, and the live
min_stop_atr=1.0 gate was comparing entries against a month-old ATR.

This test fakes the transport with the tier's exact behaviour (slice to the
first `limit` bars) and asserts `bars()` still returns the NEWEST bars.
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from alpaca_rest import AlpacaClient                        # noqa: E402

FAILS: list[str] = []


def check(name: str, cond: bool, extra: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f"  [{extra}]" if extra else ""))
    if not cond:
        FAILS.append(name)


def _series(n: int) -> list[dict]:
    """n daily bars, ascending, ENDING today (so the limit-only path finds them)."""
    out: list[dict] = []
    d = datetime.now(timezone.utc).date()
    days: list[date] = []
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d -= timedelta(days=1)
    for i, day in enumerate(reversed(days)):
        out.append({"t": f"{day.isoformat()}T05:00:00Z", "o": 100.0, "h": 101.0,
                    "l": 99.0, "c": 100.0 + i * 0.01, "v": 1000})
    return out


class FreeTierTransport:
    """Emulates `GET /v2/stocks/{sym}/bars` on the free IEX tier."""

    def __init__(self, bars: list[dict]):
        self._all = bars
        self.calls: list[dict] = []

    def __call__(self, method: str, path: str, body=None, timeout: int = 30, base=None):
        q = parse_qs(urlparse(path).query)
        limit = int(q.get("limit", ["100"])[0])
        start = q.get("start", [None])[0]
        end = q.get("end", [None])[0]
        self.calls.append({"limit": limit, "start": start, "end": end})
        rows = [b for b in self._all
                if (not start or b["t"][:10] >= start) and (not end or b["t"][:10] <= end)]
        return {"bars": rows[:limit]}          # <-- the tier's first-N truncation


def _client(bars):
    c = AlpacaClient.__new__(AlpacaClient)
    c.data_base_url = "https://data.example"
    c._request = FreeTierTransport(bars)
    return c


def test_bounded_window_returns_newest_bars():
    bars = _series(90)
    c = _client(bars)
    start, end = bars[0]["t"][:10], bars[-1]["t"][:10]
    out = c.bars("XLF", "1Day", limit=60, start=start, end=end)
    got = [b["t"] for b in out.get("bars") or []]
    check("bounded window returns 60 bars", len(got) == 60, f"n={len(got)}")
    check("last bar is the newest in the window", got[-1] == bars[-1]["t"], f"{got[-1]} vs {bars[-1]['t']}")
    check("first bar is NOT the oldest of the window", got[0] != bars[0]["t"], got[0])
    check("request over-fetched past `limit`", c._request.calls[0]["limit"] > 60,
          f"req_limit={c._request.calls[0]['limit']}")


def test_limit_only_path_unchanged():
    bars = _series(90)
    c = _client(bars)
    out = c.bars("XLF", "1Day", limit=60)
    got = [b["t"] for b in out.get("bars") or []]
    check("limit-only still computes its own start", c._request.calls[0]["start"] is not None)
    check("limit-only returns the newest 60", len(got) == 60 and got[-1] == bars[-1]["t"],
          f"n={len(got)} last={got[-1] if got else None}")


def test_start_only_path_unchanged():
    """start-only callers (market_ctx 5Min, daily_run ORB) keep the old behaviour:
    served forward from `start`, `limit` honoured as-is. Changing this would move
    the ORB's bar window, which is a strategy change and needs its own evidence."""
    bars = _series(90)
    c = _client(bars)
    out = c.bars("XLF", "1Day", limit=60, start=bars[0]["t"][:10])
    call = c._request.calls[0]
    check("start-only does not over-fetch", call["limit"] == 60, f"req_limit={call['limit']}")
    got = [b["t"] for b in out.get("bars") or []]
    check("start-only returns the first 60 (legacy)", len(got) == 60 and got[0] == bars[0]["t"])


def test_window_span_covers_holidays():
    """A 121-calendar-day daily window holds ~85 sessions: req_limit must reach it."""
    bars = _series(200)
    c = _client(bars)
    c.bars("XLF", "1Day", limit=60, start="2026-01-02", end="2026-05-03")
    req = c._request.calls[0]["limit"]
    check("req_limit covers ~85 sessions of a 121-day window", req >= 85, f"req_limit={req}")


def main() -> int:
    for fn in (test_bounded_window_returns_newest_bars, test_limit_only_path_unchanged,
               test_start_only_path_unchanged, test_window_span_covers_holidays):
        print(f"\n{fn.__name__}")
        fn()
    print(f"\n{'ALL PASS' if not FAILS else 'FAILURES: ' + ', '.join(FAILS)}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    raise SystemExit(main())
