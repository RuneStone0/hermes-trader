# VIX source, and whether three YOLO slots are three bets (2026-11-30)

Weekly strategy review, 2026-11-30. Two questions measured read-only against the
live container, its DB and Alpaca data. No orders, no parameter change. The one
code change is a prompt-string correction (VERSION 1.6.11).

## 1. The "VIX" in every bot prompt has been VIXY's ETF price since 2026-11-20

`market_ctx._vix` prefers the CBOE delayed-quote JSON, falls back to **VIXY** (the
VIX-futures ETF) via daily bars, and reports which one it used in `vix_source`.
The CBOE endpoint has answered **HTTP 403 Forbidden** on every call since
2026-11-20 14:31 UTC:

| day | logged `CBOE VIX failed` lines (yolo + daily) |
|---|---|
| 2026-11-20 | 14 |
| 2026-11-23 | 14 |
| 2026-11-24 | 13 |
| 2026-11-25 | 15 |
| 2026-11-27 | 7 |

The digest's "VIX 21.4" is **exactly VIXY's 2026-11-27 close (21.40)**; the probe
confirms `vix_source='vixy'`. So every bot has been reading an ETF price printed
in the VIX slot, and every prompt has been told "VIX 21.4" as if it were the index.

**No index substitute is reachable from the container.** Tested 2026-11-30 with
TLS reachable to all four hosts (so this is not an egress outage):

| source | result |
|---|---|
| cdn.cboe.com `_VIX.json` | HTTP 403 |
| fred.stlouisfed.org `fredgraph.csv?id=VIXCLS` | connects, read times out (25 s) |
| stooq.com `^vix` CSV | HTTP 404 |
| query1.finance.yahoo.com `^VIX` | HTTP 429 |

**Why a fixed `>= 28` on VIXY is not a VIX threshold.** Replaying the live level
test over VIXY's 1,594 split/dividend-ADJUSTED daily bars (2020-07-27 ->
2026-11-27): `close >= 28` is true on **1,402 of 1,594 session-days (88.0%)**.
The series is adjusted for VIXY's reverse splits and decays with its roll cost, so
its dollar level is not comparable across eras (range 16.02 -> 2,078). The branch
is not inert; it is arbitrary. In 2026 it fires on 44 days (April). The scale-free
branch (5d change >= +25%) fires 24 times over the sample, 3 in 2026.

**Action taken (1.6.11): name the source in the human regime text.** The text now
reads `VIX 21.4 (VIXY proxy, -6.3% 5d)` whenever the source is not the index,
pinned by `tests/test_market_ctx.py::test_regime_text_names_a_non_index_vix_source`
(and still <= 200 chars). **No threshold was touched:** deleting the level branch
would be loosening a volatility gate, and the correct replacement (a percentile of
VIXY's own trailing year, or the real index) needs an index series this box cannot
reach. Filed as a pending proposal with that requirement.

Impact, stated honestly: `vol_spike` is a **label**, not a deterministic gate -
`guards.py` passes it into the prompt text and nothing branches on it. So this is
a measurement-honesty fix and a prompt-quality fix, not a risk-control fix.

**Falsifier:** if a reachable VIX index series appears (CBOE restored, or a paid
feed), the level branch must be re-measured against it before it is trusted; if
`vix_source` ever records `cboe`, the "(VIXY proxy)" marker disappears on its own.

## 2. YOLO's three concurrent slots are ~1.5 bets, not three

YOLO's cap went 4 -> 3 on 2026-11-25. The book it holds is XLP + XLU + TLT, all
rate-sensitive defensives bought in the same risk-off bid. Pairwise daily-return
correlation:

| pair | 30d | 60d |
|---|---|---|
| XLP-XLU | +0.63 | +0.44 |
| XLP-TLT | +0.46 | +0.45 |
| XLU-TLT | +0.40 | +0.42 |
| **mean rho** | **+0.50** | **+0.44** |

With the equicorrelation approximation, N_eff = k / (1 + (k-1) rho) gives
**1.51 independent bets at 30d and 1.60 at 60d**, against 3 slots. Reference: the
18-symbol universe's mean pairwise rho is +0.42 (30d) / +0.38 (60d), so this book
is more concentrated than a random 3-name draw from the universe.

Consequence: a slot cap is a **position-count** cap, not a **factor-exposure**
cap. Three correlated defensives at 2% risk each is ~3% of equity on one macro
bet, not three independent 2% bets. This is the mechanism the 2026-11-24 pending
proposal ("cap correlated concurrent directional exposure") targets, and the
2026-11-25 auto-apply (4 slots -> 3) does not address it.

**Not deployed:** a correlation gate needs a replay of the concurrent-entry
clustering (`probes/`), and there is no such measurement yet. Filed as pending
with this table as the evidence it must beat.

**Falsifier:** replay the 55 closed YOLO entries with a correlation-aware cap; if
R does not improve (or drawdown does not fall) against the slot cap alone, slot
count is not the lever and the item closes.
