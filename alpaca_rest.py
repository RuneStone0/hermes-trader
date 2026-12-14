"""Thin, dependency-free REST client for the Alpaca Trading API.

Uses only the Python standard library (urllib + json) so the deterministic
strategies run anywhere with `python3` and no pip installs. Every call is
synchronous and short-lived — ideal for cron invocations.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

import config


class AlpacaError(Exception):
    pass


# Alpaca statuses that mean "this order is still live and may be holding
# position shares". Mirror of selfheal.OPEN_STATUSES (kept separate to avoid a
# selfheal -> alpaca_rest import cycle).
OPEN_ORDER_STATUSES = (
    "new", "accepted", "held", "partially_filled",
    "pending_new", "pending_cancel", "pending_replace",
)


def _round2(x: float) -> str:
    return f"{x:.2f}"


class AlpacaClient:
    def __init__(self, account: str):
        acct = config.ACCOUNTS[account]
        self.account_name = account
        # Normalize: accept base URLs with or without the trailing "/v2".
        base = acct["base_url"].rstrip("/")
        if base.endswith("/v2"):
            base = base[:-3]
        self.base_url = base
        self.data_base_url = config.DATA_BASE_URL.rstrip("/")
        self.key = acct["api_key"]
        self.secret = acct["secret_key"]
        if not self.key or not self.secret:
            raise AlpacaError(f"Missing API key/secret for account '{account}'")

    # -- low-level ---------------------------------------------------------- #
    def _request(self, method: str, path: str, body: dict | None = None,
                 timeout: int = 30, base: str | None = None):
        url = (base or self.base_url) + path
        data = json.dumps(body).encode() if body is not None else None
        # A transient transport failure (read timeout, DNS blip, connection
        # reset) used to escape as a bare TimeoutError and abort the WHOLE run —
        # yolo_run 2026-09-11 17:05 crashed mid-cycle on a data-host read
        # timeout during an Alpaca API degradation, losing that decision cycle
        # (the `except AlpacaError: continue` symbol guard never saw it).
        # Retry idempotent GETs once, then normalize any remaining transport
        # error to AlpacaError so callers' existing handling applies. POST/DELETE
        # are NOT retried (an order submit must never be duplicated).
        attempts = 2 if method == "GET" else 1
        last_err: "AlpacaError | None" = None
        for attempt in range(attempts):
            req = urllib.request.Request(url, data=data, method=method)
            req.add_header("APCA-API-KEY-ID", self.key)
            req.add_header("APCA-API-SECRET-KEY", self.secret)
            req.add_header("Content-Type", "application/json")
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    raw = resp.read().decode()
                    return json.loads(raw) if raw else {}
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors="replace")[:400]
                raise AlpacaError(f"HTTP {e.code} {method} {path}: {detail}") from e
            except urllib.error.URLError as e:
                last_err = AlpacaError(f"URLError {method} {path}: {e.reason}")
            except (TimeoutError, OSError) as e:
                # socket read timeouts are not wrapped in URLError by urlopen
                last_err = AlpacaError(f"{type(e).__name__} {method} {path}: {e}")
            if attempt + 1 < attempts:
                time.sleep(2.0)
        raise last_err or AlpacaError(f"request failed {method} {path}")

    # -- account ------------------------------------------------------------ #
    def account(self) -> dict:
        return self._request("GET", "/v2/account")

    # -- positions ---------------------------------------------------------- #
    def positions(self) -> list:
        return self._request("GET", "/v2/positions")

    def position(self, symbol: str) -> dict:
        return self._request("GET", f"/v2/positions/{symbol}")

    def close_position(self, symbol: str) -> dict:
        return self._request("DELETE", f"/v2/positions/{symbol}")

    def close_all(self) -> list:
        return self._request("DELETE", "/v2/positions")

    # -- orders ------------------------------------------------------------- #
    def orders(self, status: str = "open") -> list:
        return self._request("GET", f"/v2/orders?status={status}")

    def cancel_all(self) -> list:
        return self._request("DELETE", "/v2/orders")

    def cancel_order(self, order_id: str) -> dict:
        return self._request("DELETE", f"/v2/orders/{order_id}")

    def live_orders_for(self, symbol: str) -> list:
        """Still-live orders for `symbol`, INCLUDING 'held' bracket legs.

        A bracket's stop/target legs read 'held' and hold the position's whole
        qty, so ?status=open silently omits them — always scan ALL statuses.
        """
        return [o for o in self.orders_all(limit=200)
                if o.get("symbol") == symbol and o.get("status") in OPEN_ORDER_STATUSES]

    def cancel_open_orders_for_symbol(self, symbol: str) -> int:
        """Cancel every still-live order for `symbol` and return the count.

        A position's bracket legs (stop + target) hold its full qty, so a
        DELETE /v2/positions/{symbol} close 403s with 'insufficient qty
        available' until they are released. Best-effort: a cancel failure is
        skipped — if the close still 403s the caller's error path surfaces it.
        """
        cancelled = 0
        for o in self.live_orders_for(symbol):
            try:
                self.cancel_order(o["id"])
            except AlpacaError:
                continue
            cancelled += 1
        return cancelled

    def release_and_close(self, symbol: str, attempts: int = 3,
                          settle_s: float = 2.0,
                          wait_s: float = 8.0) -> tuple[dict, int]:
        """Close a position that carries a bracket: release its legs, WAIT for
        the release to land, then close — retrying the close on a 403 hold.

        Alpaca's cancel is ASYNCHRONOUS: the leg goes to pending_cancel and
        keeps holding the qty until the cancel is processed, so cancel-then-
        close in the same breath loses the race (403 code 40310000
        'insufficient qty available'; XLP 2026-09-14 — the market close 403'd
        and the position then exited on its stop instead). Poll until no live
        order remains for the symbol, and retry the close on 40310000 so a leg
        that Alpaca only surfaces a moment later is still released.
        Returns (close order, legs cancelled).
        """
        released = 0
        last: "AlpacaError | None" = None
        for i in range(max(1, attempts)):
            released += self.cancel_open_orders_for_symbol(symbol)
            deadline = time.monotonic() + wait_s
            while time.monotonic() < deadline and self.live_orders_for(symbol):
                time.sleep(settle_s)
            try:
                return self.close_position(symbol), released
            except AlpacaError as e:
                msg = str(e)
                if "40410000" in msg or "position does not exist" in msg.lower():
                    return {}, released  # already flat — nothing to close
                if "40310000" not in msg:
                    raise
                last = e
                if i + 1 < attempts:
                    time.sleep(settle_s)
        raise last or AlpacaError(f"could not close {symbol}")

    def submit_order(self, order: dict) -> dict:
        return self._request("POST", "/v2/orders", body=order)

    def order(self, order_id: str) -> dict:
        return self._request("GET", f"/v2/orders/{order_id}")

    def orders_all(self, limit: int = 100) -> list:
        """Recent orders across ALL statuses. NOTE: ?status=open silently omits
        'held' bracket legs — never use it for coverage/protection scans."""
        return self._request("GET", f"/v2/orders?status=all&limit={int(limit)}&direction=desc")

    def bracket_order(self, symbol: str, qty: float, side: str,
                      stop_price: float, target_price: float,
                      entry_price: float | None = None,
                      entry_type: str = "market",
                      time_in_force: str = "day") -> dict:
        """Submit a bracket order: entry + take-profit + stop-loss (2:1 R/R).

        side is 'buy' (long) or 'sell' (short). Alpaca infers the opposite side
        for the take-profit/stop-loss legs from the entry side.
        """
        order: dict = {
            "symbol": symbol,
            "qty": str(int(qty)) if float(qty).is_integer() else str(qty),
            "side": side,
            "type": entry_type,
            "time_in_force": time_in_force,
            "order_class": "bracket",
            "take_profit": {"limit_price": _round2(target_price)},
            "stop_loss": {"stop_price": _round2(stop_price)},
        }
        if entry_type == "limit":
            order["limit_price"] = _round2(entry_price or 0.0)
        return self.submit_order(order)

    # -- market data -------------------------------------------------------- #
    def latest_trade(self, symbol: str) -> dict | None:
        """Live last-trade for a symbol (data host, free tier OK).

        Returns {'price': float, 'time': str} or None (unknown symbol / feed
        gap). This is the price Alpaca brackets are validated against, so it —
        NOT the last daily close — is the correct execution reference."""
        try:
            r = self._request("GET", f"/v2/stocks/{symbol}/trades/latest",
                              base=self.data_base_url)
            t = (r or {}).get("trade") or {}
            px = t.get("p")
            if px is None:
                return None
            return {"price": float(px), "time": t.get("t")}
        except AlpacaError:
            return None

    def bars(self, symbol: str, timeframe: str = "1Day", limit: int = 100,
             start: str | None = None, end: str | None = None,
             adjustment: str = "all", feed: str | None = "iex") -> dict:
        """Bars payload: the raw Alpaca response dict ({"bars": [...], "symbol":...}).

        The annotation said `list` until Sep 2026 while every caller already did
        `.get("bars", [])` — the type checker believed the annotation and flagged
        correct code, which is how a wrong annotation turns into noise. It is a
        dict; the "bars" value is the list.

        `feed="iex"` is passed EXPLICITLY (default here) and that is load-bearing
        on the free tier: with an explicit `end` reaching today, the default feed
        resolution falls back to SIP and the request dies with
        `HTTP 403 "subscription does not permit querying recent SIP data"`, while
        `feed=iex` returns the same window happily. Verified 2026-09-28: 5Min QQQ
        2026-09-18..2026-09-28 -> 403 without it, 573 bars with it. The free tier
        can only ever read IEX, so asking for it cannot reduce entitlement; it
        only removes the failure mode.
        """
        # The free IEX data tier returns an empty first page (bars: null) for
        # limit-only requests — back-compute a start date far enough back to
        # cover `limit` bars when neither start nor end is given.
        #
        # Second free-tier quirk (the one that bites): with `start` set, the API
        # returns bars in ASCENDING order and truncates to the FIRST `limit` bars
        # of the window — so a window holding more bars than `limit` silently
        # drops the MOST RECENT data and every indicator runs on stale closes.
        # When `end` is ALSO given the caller is asking for a bounded historical
        # window, and `limit` was a bar-count hint, not the answer size: e.g.
        # r_telemetry/yolo_run asked for 60 daily bars over a 122-day window and
        # got the OLDEST 60, i.e. an ATR measured ~25 sessions BEFORE the entry.
        # That made `trades.stop_atr` read 1.94 against a designed 1.5 and the
        # live min_stop_atr gate compare against a month-old ATR (caught
        # 2026-12-14). So over-request to cover the whole window and slice the
        # tail back to `limit` below.
        if limit:
            bars_per_day = {
                "1Min": 390, "5Min": 78, "15Min": 26, "30Min": 13, "1Hour": 7,
                "1Day": 1,
            }.get(timeframe, 1)
            auto = start is None and end is None
            if auto:
                trading_days = (limit + bars_per_day - 1) // bars_per_day
                calendar_days = int(trading_days * 1.7) + 3  # weekends/holidays + margin
                start = (datetime.now(timezone.utc) - timedelta(days=calendar_days)).strftime("%Y-%m-%d")
            elif end:
                try:
                    _e = datetime.strptime(end, "%Y-%m-%d").date()
                    _s = (datetime.strptime(start, "%Y-%m-%d").date() if start
                          else datetime.now(timezone.utc).date() - timedelta(days=int(limit / bars_per_day * 1.7) + 3))
                    calendar_days = max(1, (_e - _s).days)
                except (TypeError, ValueError):
                    calendar_days = None
            else:
                calendar_days = None      # start-only: served forward from `start`
            if calendar_days is not None:
                need = int(calendar_days * 0.72 * bars_per_day) + bars_per_day + 5
                req_limit = min(10000, max(limit, need))
            else:
                req_limit = limit
        else:
            req_limit = limit

        params = [f"timeframe={timeframe}", f"limit={req_limit}", f"adjustment={adjustment}"]
        if feed:
            params.append(f"feed={feed}")
        if start:
            params.append(f"start={start}")
        if end:
            params.append(f"end={end}")
        qs = "&".join(params)
        data = self._request("GET", f"/v2/stocks/{symbol}/bars?{qs}",
                             base=self.data_base_url)
        if req_limit > limit and data.get("bars"):
            data["bars"] = data["bars"][-limit:]  # keep the newest `limit`
        return data

    def clock(self) -> dict:
        return self._request("GET", "/v2/clock")
