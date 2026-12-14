"""The weekly review's settled findings — questions that are ANSWERED.

Purpose: the nightly self-improve routine read `lessons_learned.md` and
`strategy_proposals.md` and re-derived the same handful of proposals from them
every night for two weeks (the same ATR-stop, sector-relative-strength and
"config drift" items, re-filed unchanged, several of them not even testable as
written). This file is handed to that routine as `settled_findings` with the
instruction not to re-propose anything here without naming the new measurement
that overturns the recorded verdict.

Rule for adding an entry: a verdict may only be added or changed by a
MEASUREMENT, and the measurement must be named. "We think this is fixed" is not
a verdict. Entries carry: the question, the verdict, and the evidence.

Newest first.

---

## 1. "YOLO enters with noise-tight stops — scale stops to ATR / add a low-vol guard"
**VERDICT: FIXED IN CODE 2026-09-17. Do not re-propose.** Measured and closed
2026-09-28.

Evidence — stop distance in ATR per trade, measured from live 5-min bars
(`reports/r_distribution_2026-09-28.md`):
- trades opened 2026-09-08..09-10: 0.143, 0.243, 0.312, 0.385, 0.542, 0.802 ATR
- trades opened 2026-09-14..09-24: 1.107, 1.28, 1.26, 1.576, 1.365, 1.492, 1.523,
  2.07, 2.743, 2.866, 2.989 ATR

The four sub-0.6-ATR stops are exactly the trades whose MFE exceeded +1R and
which still closed red (GLD MFE +1.087R -> realised -1.07R; XLU MFE +2.052R ->
realised -1.04R). Every trade opened since 2026-09-14 is at 1.1-3.0 ATR. The
2026-09-17 fix that validates bracket geometry against the LIVE price with a
minimum distance is visible in the data and working.

**AMENDMENT 2026-11-02 — the defect was only half-fixed, and is now closed in code
(VERSION 1.6.7).** The verdict above was too generous on one point: the
2026-09-17 fix is a *% of live price* floor (`min_stop_dist_pct = 0.002`) plus
prompt wording, NOT an ATR-denominated check. New measurement that overturns
"every trade opened since 2026-09-14 is 1.1-3.0 ATR": NVDA opened **0.86 ATR** on
2026-10-06 (−1.26R) and AMZN **0.98 ATR** on 2026-10-09 (−0.77R) — both after the
fix. The whole sub-1.0-ATR cohort is 7 trades, **0 wins, −7.94R**, while the
≥1.0-ATR cohort (n=26) is **+8.17R / +0.314R avg**. Mechanism measured at scale
(`reports/stop_distance_2026-11-02.md`): 7,801 mechanical uptrend entries at a
0.15-ATR stop return **−0.357R** (t −24.4), versus +0.050R at 1.0 ATR and +0.091R
at 2.5 ATR, same ordering out-of-sample. Fixed in code: `config.YOLO["min_stop_atr"]
= 1.0`, enforced in `yolo_run._open_action` as a fail-closed REJECT (never by
widening the stop, which would raise dollar risk at the same qty), pinned by
`tests/test_yolo_stop_atr.py`. The knob is deliberately NOT in `YOLO_TUNE`.
Residual: the guard fixes the *floor*, not the entry signal — a 1.0-2.5 ATR stop
still only yields +0.05 to +0.09R in the mechanical control.

## 2. "Gate long entries on own-instrument trend + non-negative 5d RS vs SPY (when breadth is narrow)"
**VERDICT: TESTED 2026-09-28 — NOT SUPPORTED. Do not re-propose without new data.**

Evidence — `backtest_mr.py` §12, variant `CTRL_trend_rs`, same universe (19 ETFs),
same 2.5x ATR stop, same 3-bar hold, same fee/slippage model, fresh bars fetched
2026-09-28 (window to 2026-09-25):

| variant | n | win% | avgR | totR | maxDD_R |
|---|---|---|---|---|---|
| CTRL_long_beta (no gate) | 2445 | 56.1% | +0.036 | +87.82 | 31.1 |
| CTRL_trend_rs (+gate) | 1016 | 56.5% | +0.038 | +38.54 | 24.4 |

Difference +0.002R per trade, Welch t = +0.10, 95% CI [-0.035, +0.040] — straddles
zero. The gate removes 58% of the trades to buy the same expectancy per trade
(it does cut max drawdown 31.1 -> 24.4 R and halves time in market; that is an
exposure choice, not an edge). Unconditional version tested, NOT the
narrow-breadth-conditional version — a conditional test needs a breadth series
and has not been run. If you re-open this, state that you are testing the
CONDITIONAL version and produce its numbers.

## 3. "Config drift: notes say YOLO sits at the floors (0.05 / 0.01 / 1) but live knobs read 0.25 / 0.02 / 4.0"
**VERDICT: NOT DRIFT — a misreading of the tuning bounds as a live state. Closed
2026-09-28.**

`config.YOLO_TUNE` bounds are `max_position_pct (0.05, 0.9)`,
`max_risk_pct (0.01, 0.1)`, `max_concurrent_positions (1, 10)`. Those are the
tuner's MINIMUM/MAXIMUM *allowed* values, not a floor the bot sits at. The live
knobs (0.25 / 0.02 / 4.0) sit at no bound, and no code reads them as "at the
floors". Nothing to reconcile; the phrase "we are already at the floors" was never
true and must not be used as an argument. Cite `config.YOLO_TUNE`, never the
lessons tail, when discussing sizing bounds.

## 4. "No entries into HIGH-impact event windows"
**VERDICT: ALREADY IMPLEMENTED — verify, do not propose.** `config.EVENT_GUARD`
is enabled with `blackout_min 30`, `blackout_importance 1`,
`event_day_importance 1`, `event_day_size_cut 0.5`,
`block_overnight_into_fomc True`, and `guards.entry_gate()` /
`guards.size_factor()` / `guards.fomc_block_new_overnight()` are wired into
`daily_run.py`, `mr_run.py` and `weekly_run.py` on every entry path. Observed
working live: 2026-09-23 the YOLO entry was cut to 50% size and journaled as
"50% on an event day". A proposal to add this is a duplicate; if the guard is
judged insufficient, the proposal must name the specific event it failed to
block.

## 5. "Hold all parameter changes until the 30-closed-trade gate clears"
**VERDICT: ALREADY ENFORCED mechanically.** `config.MIN_CLOSED_TRADES_TO_TUNE = 30`
and the tuner's own gate (`self_improve._tuning_gate`) refuses to apply a change
below it. This is process, not a proposal; re-proposing it changes nothing.

## 6. "Fee/cost drag is a source of the loss"
**VERDICT: DISPROVED.** Fees measured across all three books: $0.26 DAILY + $0.10
MR + $0.41 YOLO against a YOLO net of -$206.28 and -9.09R. Cost drag explains
none of the result. Do not spend a cycle on cost.

## 7. "The -1.74R tail is an execution defect (fills beyond the stop)"
**VERDICT: MEASURED 2026-09-28 — a gap through a noise-tight stop, not an
execution defect.** The trade in question (SLV, 24 sh, entry 61.0000, stop
59.47012, exit 58.3392, opened 2026-09-09 16:33, closed 2026-09-10 13:34) shows
MFE +0.451R / MAE -1.902R: it was carried overnight and the next session opened
through the stop, so it filled ~1.1 below a stop that was only 0.802 ATR wide.
The resting stop did what a resting stop can do. Any future execution proposal
must first show that the fill was worse than the first trade PRINTED beyond the
stop, which this trade does not.

---

## 8. "The copy bot has produced no trade — the feed or the reader must be broken"
**VERDICT: NOT BROKEN. The source published nothing copyable. Measured 2026-10-05
(14 posts, `x_posts` table + journal).**

Every post the bot has seen since it went live (2026-09-29), dispositioned:
11 → `ignored` "no trade" (profit brags, follower thanks, trading philosophy,
Robinhood-summit chatter, two NYC sunsets); 2 → `review` (his two "next full port
play" teases — the ticker existed only in the attached image, so the text reader
parked them **on purpose** instead of guessing); 1 → `rejected` (2026-10-01
"$AMZN full ported, then exited at small profit" — an exit of something the bot
never held). Zero entries, and correctly so: he has not yet named a ticker in
text. If a future review calls this bot idle-and-broken, it must first show a post
whose TEXT named an instrument and produced no action.

## 9. "A read can be missing from the journal even though it happened"
**VERDICT: DEFECT FOUND AND FIXED 2026-10-05 (`bdef56d`, VERSION 1.6.2).**

The `kind == "close"` branch of `x_copy_run.run()` wrote the outcome to the
`x_posts` table and journaled nothing when the exit was not mirrored — the only
terminal branch that did. Measured: **14 `x_posts` rows against 13 disposition
journal lines**; the missing one is exactly the 2026-10-01 AMZN rejected exit
(state=`rejected`, kind=`close`, confidence 0.75). The module's own contract says
a post is "recorded as read-and-ignored with the reason, never quietly dropped" —
that is why this is a defect and not a style choice.

The general rule: **a decision written to a table but not to the journal is
invisible to the person reading the dashboard.** Audit a bot by counting the rows
it dispositioned against the lines it wrote; any gap is a silent drop. A
regression test now pins it (`tests/test_x_copy.py`, fails on the old code).

## 10. "The copy bot should read the ticker out of the attached image"

**VERDICT: the path proposed is measured closed; the idea is not dead, its route
changed.**

Asked directly about the image-only post the reader parked as `review` (id
`2104582454606799186`, "can't wait to blast all of this at my next full port
play"), the feed's own search tool answers `image_present: true,
image_readable: false` — with the tool verifiably called (`x_search_calls: 1`,
`x_posts_fetched: 4`), so it is not a refusal to try. It can see that media
exists; it cannot see what is in it. Probe: `probes/probe_image_read.py`.

Scale of what that leaves on the floor: **25 of the 31 posts** in the live
`x_posts` table carry media. For this account the image is not a corner case, it
is the main place an actionable ticker would sit.

Remaining route: the official X API returns `attachments.media_keys` and media
URLs (paid bearer token), and those URLs can be handed to a vision model as an
image input. That is a NEW source whose availability has to be proven, and it
still faces the original bar — a recall measurement on a labelled set before it
may trade, because a vision path that invents a ticker is worse than one that
parks it. Until then an image-only post stays `review` with the reason saying so,
which is what it does today.

**Related measurement from the same investigation:** with the reader's rules
tightened to see named interests (2026-10-11), re-reading all 31 live posts
yields exactly **1** actionable post — 2026-10-05, "interesting names to maybe
full port: $ORCL … $RDDT … $AMZN". The other 30 stay `none`, correctly: the
mocking "trading $snap stock is literal masochism" is not a short, "sunset from
the full port apartment" is not a signal, and a Druckenmiller quote is not a
position. One in 31 is the honest rate for a source whose real calls are paid,
and it is the reason the mention rules must not be loosened to manufacture more.

---

## 11. "A closed loss worse than −1R means the stop was absent, late, or badly filled (execution defect)"

**VERDICT: MEASURED 2026-10-12 — both >1R losses in the book are overnight gaps
through a resting stop. Not a defect. Do not re-propose without a fill worse than
the first trade printed beyond the stop.**

Two trades in 23 closed rows lost more than one risk unit, and both were carried
overnight:

* **SLV 2026-09-09→10, −1.74R** (closed already in item 7: MFE +0.451R / MAE
  −1.902R, a 0.802-ATR stop).
* **NVDA 2026-10-06→08, −1.26R.** Entry 242.03, stop 235.74696, exit 234.1275.
  Measured from the feed's own 5-min bars: the last print of the 2026-10-07
  session was **237.42**, and the first 5-min bar of 2026-10-08 **opened at
  234.795** — already 0.95 below the stop — with the bar low 233.87. The fill at
  234.1275 is *inside* that first bar and better than its low, so the resting stop
  did what a resting stop can do; the gap is the cost. NVDA's measured MFE is
  +0.102R: the trade never worked, and no exit rule could have saved it.

Cost of the gap class, measured: 0.74R (SLV beyond −1R) + 0.26R (NVDA) =
**1.00R of the book's −5.46R total = 18.3% of all YOLO losses**. That is the price
of the overnight hold the user explicitly enabled — the real mitigation is position
size into a known event window (which the event guard already halves), not a wider
stop. Probe: `probes/probe_week2_2026-10-12.py`.

## 12. "Gate long entries away from the top of the instrument's 20-day range (YOLO buys the high)"

**VERDICT: TESTED 2026-10-12 ON 35,701 SYMBOL-SESSIONS — NOT SUPPORTED. The
effect does not exist at scale. Do not deploy; do not re-propose without a new
mechanism.**

Why it was worth testing: this was the ONLY entry-side feature that separated the
live YOLO book's winners from its losers. In-range position = (entry − 20d low) /
(20d high − 20d low), measured per closed trade from daily bars
(`probes/probe_entry_quality.py`): the 4 winners' median was **0.60**, the 15
losers' **0.83**; and the five entries taken at **≥0.90 of the range went 0 for 5,
sum −3.59R, avg −0.72R**, against avg −0.13R for the other 14. All five of those
top-decile entries also failed to reach +1R MFE. Suspicious-looking — and n=5.

The mechanism, tested properly (`backtest_mr.py --range-study`, report
`reports/range_position_2026-10-12.md`; mechanical long at each session close,
2.5×ATR14 stop, 2:1 target, 10-bar horizon, stop resolved before target, 19-ETF
universe, bars through 2026-09-25):

| in-range bucket | n | med MFE R | MFE≥1R | avg R | win% |
|---|---|---|---|---|---|
| <0.2 | 5513 | +0.72 | 1789/5513 | +0.151 | 57.6% |
| 0.2–0.4 | 5182 | +0.64 | 1445/5182 | +0.096 | 53.9% |
| 0.4–0.6 | 5481 | +0.62 | 1506/5481 | +0.089 | 54.2% |
| 0.6–0.8 | 6946 | +0.65 | 1921/6946 | +0.114 | 55.5% |
| 0.8–0.9 | 5030 | +0.66 | 1435/5030 | +0.146 | 57.6% |
| ≥0.9 (top decile) | 7549 | +0.61 | 1942/7549 | +0.116 | 56.4% |

Entries at ≥0.90 of range: **+0.116R** (n=7549). Entries below 0.90: **+0.119R**
(n=28152). Difference **−0.002R, Welch t=−0.21, 95% bootstrap CI
[−0.023, +0.019]** — straddles zero. Restricted to up-trend sessions (close >
SMA50 and SMA50 rising, the tape YOLO actually selects): +0.104R (n=6248) vs
+0.097R (n=13697), difference **+0.007R, t=+0.53, CI [−0.019, +0.033]** — also
straddles zero. Median MFE is flat (0.61–0.72R) in every bucket.

Conclusion: **buying near the 20-day high is not the defect; the live 0-for-5 was
noise** (P(0 wins in 5 | the book's 32% win rate) = 14.5%). Recording it here so
next week's review does not re-derive it from the same 19 rows. The real open
question is unchanged and unnamed by any feature measured so far: what makes
YOLO's 6-of-19 entries reach +1R MFE at all. Caveat carried by the study:
forward windows overlap, so the effective sample is far below the nominal n.

## 13. "The copy follower is worth keeping — build on it (paid X read token, image reading, mention signals)"
**VERDICT: REMOVED AS A STRATEGY 2026-10-15. Do not re-propose.** Rune's decision,
relayed from the politiupdate profile: the sleeve is deleted outright, not paused.

Measurement: the feed was the sole consumer of xAI's server-side `x_search` tool and
made up the whole "X posts fetched" line on the xAI bill — **$21.33/week** at $0.005
per post fetched plus **$6.79/week** of Grok tokens (**~$122/month**) — for 4,300
billed fetches/week that bought **~21 genuinely new posts (0.49% useful, ~$1.02 per
captured post)**, while polling 144x/day with no date bound on the question. It
never traded: shadow mode, no Alpaca account, 0 copy trades and 0 trade rows with a
`signal_post_id`. Findings #8, #9 and #10 above are therefore historical — there is
no code left for them to apply to (`tests/test_x_copy.py` was deleted with it).

Falsifier: a captured post whose TEXT named an instrument AND a positive net-R book
over >= 30 closed trades, at under ~$0.05 per captured post.

## 14. "The nightly self-improve loop is running and genuinely finds nothing (15 consecutive nights of '0 lessons, 0 proposals')"
**VERDICT: FALSE — the answer was being TRUNCATED at `max_tokens=4000`, and the
truncation was laundered into a no-op. Fixed in v1.6.5 (2026-10-19).**

Measurement, live in-container 2026-10-19 on the routine's real payload
(15,095-char user message, 5,983 prompt tokens, `deepseek-flash`):

| max_tokens | finish_reason | reasoning tokens | content | outcome |
|---|---|---|---|---|
| 4,000 (the live setting) | `length` | 2,559 | 5,235 chars, cut mid-JSON | `_extract_json` → `{}`; `isinstance(out, dict)` passes; routine prints "appended 0 lessons; Auto-tuned 0 setting(s); 0 structural proposal(s)" and exits 0 |
| 8,000 (same payload) | `stop` | 5,253 | 6,812 chars | **8 lessons + 4 proposals** |

`advisor.chat()` returned only `content`, so a starved call and a genuinely empty
one were indistinguishable — the same failure class as the September decision-path
starvation (`_DECISION_MAX_TOKENS = 8000`), never applied to the review call. The
loop is the only adaptation mechanism the system has; `lessons_learned.md` had not
been appended since 2026-09-25.

**Standing rule:** never conclude the loop "has nothing to say" from its summary
line. Check `finish_reason` and the content length. An unreadable answer now
journals an `error`; a genuine empty answer journals a visible `no-op`.

**Falsifier / what a real no-op looks like:** `finish_reason='stop'`, a parseable
object, both lists empty — that is now a distinct journaled row, so the two cases
can be told apart from the database instead of from a log line.

## 15. "weekly_pullback is dead — zero trades in 7 weeks"
**VERDICT: NOT BROKEN — RARE. Do not re-propose 'fix the weekly sleeve' without
naming a broken invariant. (2026-10-19)**

Measurement: the job executes every weekday at 14:45 UTC (`/data/logs/weekly.log`,
rc=0 every run — its log lines were empty because the two skip paths printed
nothing, fixed in v1.6.5). Its trigger (price within 1×ATR(14) of the 100d SMA)
fired on **76 of 1,944 backtest sessions = 3.9%**, i.e. ~10 setups/year, so zero
setups in the ~35 looks since 2026-09-01 has **p = 0.25** — ordinary. At that rate
the sleeve needs **~3 years** to reach `MIN_CLOSED_TRADES_TO_TUNE` (30).

**Falsifier:** a weekday where `weekly.log` has no entry, a run with rc≠0, or a
skipped setup whose reason is anything other than "no pullback to SMA today".

## 16. "The journal's EVENT COUNTS tell you how often a bot ran or took a decision"
**VERDICT: NO — they undercount by construction. Read the last event's AGE and
the job log. (2026-10-19)**

`db.log_event(..., dedup=True)` refreshes the timestamp of the last identical
`(account, strategy, decision, reason)` row instead of inserting a new one, so the
digest's `weekly_pullback skip n=2` represents ~35 evaluated runs and
`daily_orb skip n=4` a month of 5-minute ticks. The dedupe is deliberate (it keeps
the journal readable and makes the dashboard's "age of last decision" meaningful);
the mistake is reading counts as activity. This is the same trap as #2 in the
skill's pitfalls — audit by counting what a bot *dispositioned* against what it
*journaled*, and use the log for run frequency.

## 17. "Exit telemetry (MFE/MAE, stop distance in ATR) is missing, so an exit defect cannot be measured"
**VERDICT: FALSE — it is implemented and populated. Do not re-propose. (2026-10-19)**

The nightly routine filed this again on 2026-10-19, seeded by its own stale lesson
("exit_telemetry is absent for YOLO/DAILY"). Measured by probe against the live DB:

| book | closed | mfe_r | mae_r | stop_atr |
|---|---|---|---|---|
| yolo | 23 | 23 | 23 | 23 |
| mr_rsi2 | 4 | 4 | 4 | 4 |
| daily_orb | 1 | 1 | 1 | 1 |
| weekly_pullback | 0 | — | — | — |

`r_telemetry.py` fills all three from 5-min bars at close. Telemetry is absent only
for the book with no trades. The capture / stop-quality analysis in the 2026-10-19
review is computed from these columns, which is the proof they are usable.

**Falsifier:** a closed row with `telemetry_at` set but `mfe_r` NULL, or any book
with trades and <100% coverage.

## 18. "Stale regime numbers in the lessons tail are harmless context"
**VERDICT: NO — a lesson that states live market numbers is read as CURRENT state
for weeks by every bot prompt. (2026-10-19)**

Measured: the lessons tail that every bot prompt carries still described "SPY above
20d/50d/200d, VIX 14.9, ATR%ile 14, breadth 27%" while the live tape was VIX 18.83
(+8.7% 5d), ATR%ile 24.4, SPY BELOW its 20d, breadth 72.7. The routine itself
flagged the contradiction on 2026-10-19. Rule: a lesson may cite a number as
*evidence for a verdict*; it must not present it as the present state.

**Falsifier:** a bot decision whose rationale quotes a regime input that does not
match that run's own `market_context` block.

## 19. "YOLO: bank half the position at +0.35R (the measured median excursion) instead of only at the fixed target"
**VERDICT: REJECTED BY REPLAY 2026-10-26 — the scale-out costs R at EVERY threshold
tested, and it costs more out-of-sample than in-sample. Do not re-propose.**

The proposal arrived with its own falsifier ("if the trades that tag +0.35R and
continue to >=1R lose more on the sold half than the round-trippers gain, i.e. net
expectancy delta <= 0R, the scale-out is eating the tail"). Measured, not argued:
`probes/replay_exit_rule.py` walks 5-min bars from each closed YOLO trade's entry
timestamp, requires the level to trade BEFORE that trade's own stop (a bar holding
both counts as "not bankable"), then re-prices the trade with 50% sold at the level
and the remainder exiting exactly as it actually did, plus one extra sell fee.

| level | trades bankable | sum R after | delta vs actual |
|---|---|---|---|
| 0.25R | 19/30 | −3.16 | **−0.79R** |
| 0.30R | 15/30 | −3.99 | −1.61R |
| **0.35R (proposed)** | **13/30** | **−4.46** | **−2.09R** |
| 0.40R | 12/30 | −4.72 | −2.34R |
| 0.50R | 11/30 | −5.24 | −2.86R |
| 0.75R | 9/30 | −4.69 | −2.31R |
| 1.00R | 9/30 | −3.57 | −1.19R |

Actual book: −2.38R over 30 trades. At 0.35R the change helps **6 round-trippers by
+2.80R** and costs **7 runners −4.88R** — the right tail pays for the whole book.
Chronological split at 0.35R: first 15 trades **−0.18R**, last 15 **−1.90R**, i.e.
the case gets worse as the sample gets more recent, not better.

The motive was real — capture −0.114 says the book gives back offered upside — but
a scale-out does not fix capture, it caps it. Capture is a *description* of the R
distribution, not a mandate to sell into it.

**Falsifier (would reopen):** a replay in which the delta turns positive at some
level AND stays positive in both chronological halves. Not observed at any level.

## 20. "YOLO: require a minimum realistic excursion of 0.5R of ATR-normalised headroom before entering"
**VERDICT: NOT SUPPORTED — its motivating split is look-ahead, and the pre-entry
proxy it names measures the WRONG SIGN. Do not deploy. (2026-10-26)**

The split it cites is real: on the 30 closed rows, trades that ever offered >= 0.5R
(MFE) are **n=11, +11.18R, avg +1.02R** while the other **n=19 are −13.55R, avg
−0.71R**. But MFE is only knowable *after* the entry — that decomposition says the
losses live in entries with no follow-through, it says nothing about whether a
pre-entry filter can find them in advance.

The only pre-entry implementation the proposal names is ATR-normalised headroom to
the obvious resistance, and every closed trade's `decision_json` stores the snapshot
the LLM saw (`high_20d`, `low_20d`, `atr14`), so it is measurable on 21 of the 30
rows (the 9 pre-2026-09-17 rows carry no snapshot). Measured:

- Pearson **r(headroom_atr, realised MFE) = −0.372** (n=21) — the sign is *opposite*
  to the proposal; more room to resistance predicted *less* follow-through.
- headroom >= 2×ATR: n=4, 25% reached 0.5R, avgR +0.43
- headroom < 2×ATR: n=17, 47% reached 0.5R, avgR +0.24

And the same underlying variable is already measured at scale: the 2026-10-12
range-position study over **35,701 symbol-sessions** found entries at >=0.90 of the
20-day range vs below differ by **−0.002R** (Welch t=−0.21, 95% CI [−0.023, +0.019]),
+0.007R (t=+0.53) inside up-trends. Headroom-to-the-high is a monotone transform of
range position on the long side, so that study IS this question at n=35,701 and it
is empty.

**Falsifier (would reopen):** a large-n study in which ATR headroom predicts
MFE >= 0.5R with a POSITIVE coefficient whose 95% CI excludes zero on the 19-ETF
universe. The live 21-row measurement points the other way, so a reopen needs to
explain that first.

## 21. "Standing rule: judge every future parameter change on realised capture, not win rate"
**VERDICT: ACCEPTED AS A REPORTING CONVENTION (2026-10-26) — but with the caveat
that capture is a descriptor, not a target (see #19).**

The payoff geometry that makes win rate non-diagnostic, measured on the 30 closed
YOLO rows: average win **+1.27R** (n=10) against average loss **−0.75R** (n=20), a
**1.68:1** payoff. The book therefore needs a **37.2%** win rate to break even and
achieves **33.3%** — a 4-point shortfall. "33% win rate" and "−0.08R expectancy" are
the same fact, and only the second one is actionable. Adopted: reviews report R
expectancy, capture and payoff geometry; a win-rate-only improvement is not evidence
of improvement. `r_telemetry.py report` computes capture per book and the weekly
digest prints it.

**Falsifier:** a book whose expectancy improves while capture falls *and* the R
distribution's right tail is unchanged — that would mean capture is the wrong
descriptor and this convention should be retired.

## 22. "MFE/MAE are trustworthy R-denominated measurements of what the trade was offered"
**VERDICT: FALSE AS OF v1.6.5 — they were measured on DIVIDEND-ADJUSTED bars against
RAW fill prices. FIXED IN CODE 2026-10-26 (v1.6.6, commit c08971e).**

`r_telemetry._bars_in_window` called `AlpacaClient.bars()` with its default
`adjustment="all"` (split + dividend adjusted) while `entry_price`, `stop_price` and
`exit_price` are the raw prices the broker filled. For a dividend payer the whole
5-min window is shifted by the cumulative dividend — a few tenths of a percent of
price, i.e. a large fraction of R on a tight stop, with the sign flipping between
longs and shorts. Verified live by asking for the same window twice, adjusted and
raw (identical bar counts):

| id | symbol | side | stop width | stored (adjusted) MFE | raw MFE |
|---|---|---|---|---|---|
| 4 | XLU | short | 0.40% | **+2.052R** | **+0.228R** |
| 3 | XLB | long | 0.55% | −0.484R | +0.328R |
| 7 | XLP | short | 2.0% | +0.474R | +0.150R |
| daily_orb 1 | SPY | short | 0.48% | +0.878R | **+0.356R** |

Every stored value matched the adjusted measurement exactly, so the columns were
consistently wrong in that direction, not noisy. Two conclusions this system had
been carrying were built on the corrupted values and are now retired:

1. "The Sep-8/9 XLU short was offered +2.05R and gave it all back" — it was never
   offered more than +0.23R; the trade simply went wrong.
2. "DAILY's single trim kept only 24% of an 0.878R move" — the offer was 0.356R and
   the capture was **60%**, which is the healthy side of the original question.

Fix: request `adjustment="raw"` for the excursion window (indicators still use
adjusted daily bars, which is correct for SMA/ATR), add `backfill --force` to
re-measure, pin the call in `tests/test_r_telemetry.py::test_excursions_use_raw_bars`,
and re-measured all 37 closed rows on deploy. YOLO's aggregate barely moved
(median MFE 0.355 → 0.310, capture −0.106 → −0.114) because most of its symbols had
no dividend inside the hold; the damage was concentrated in the tight-stop trades,
which is exactly where it does the most harm to a reading of R.

**Falsifier:** a stored `mfe_r` that does not equal a fresh raw-bar measurement of
the same window.

---

## 23. "Total R (+0.24) and net PnL (−$90.31) on YOLO disagree — the R denominator must be mis-computed, and every R-based judgement needs restating"
**VERDICT: MEASURED 2026-11-02 — the R DENOMINATORS ARE CORRECT; the gap is a unit
conversion error in the question, not a defect. Do not re-propose "audit the R math".**

Evidence — every one of the 33 closed YOLO rows recomputed from the journal as
`net_pnl / (|entry − stop| × qty)` (probe on the live DB, 2026-11-02):
- recomputed Σ R = **+0.245** (the reported `total_R` is +0.24) — it reproduces exactly;
- Σ net = **−$90.31**, Σ initial dollar risk = **$563.27**, so mean 1R = **$17.07**
  over a range of **$3.18 → $52.24 (16.4×)**;
- the per-trade notional cap is **not** binding: position notionals run $263-$795
  against a $2,500 cap (`max_position_pct` 0.25 of ~$10k), and realised risk is
  0.03-0.52% of equity against a 2% cap. The binding dial is the LLM's own
  `size_pct`, not the cap the question blamed.

So `total_R` sums unitless R (each trade weighted equally) while the dollar total
weights each trade by its own (arbitrary) risk. Neither is wrong; they answer
different questions. Is the sizing informative? `corr(risk $, R) = −0.20`
(t = −1.15, n=33) — **indistinguishable from noise**, and the risk quartiles are
non-monotonic (−0.52R / +0.69R / +0.38R / −0.47R), so there is no evidence the
model's conviction sizes carry information either way. Consequence: the account's
−0.90% is a sizing tilt, not an edge measurement, and `total_R` remains the
correct unit for EDGE — but it must never be quoted as an economic result.

**Falsifier:** a stored `total_R` that does not equal Σ `net_pnl / (|entry−stop| × qty)`,
or a documented case where the notional cap actually clamps an entry.

## 24. "YOLO's low-MFE cohort clusters in SPY-below-20d / low-ATR entry-time tape, so a regime-conditional stand-down would fix the flat capture"
**VERDICT: RETIRED 2026-11-02 — direction is opposite to the hypothesis and the
buckets are confounded with calendar time. Do not re-propose tape-state bucketing.**

Evidence — all 26 closed YOLO rows with an `entry_time` (7 pre-2026-09-17 rows have
none), bucketed on the last completed session BEFORE the entry (no look-ahead),
SPY distance-to-20d and SPY ATR14 percentile over a trailing 250 sessions:
- SPY < −1% vs 20d: n=6, avgR **+0.156** (med MFE 0.209)
- SPY −1..0%: n=9, avgR **+0.464** (med MFE 0.288)
- SPY > 0%: n=11, avgR **+0.275** (med MFE 0.505)
- ATR%ile < 33: n=11, avgR **+0.609** — the BEST bucket, i.e. the opposite of "the
  low-ATR tape is where follow-through stalls"
- ATR%ile 33-66: n=15, avgR +0.096

No SPY bucket holds ≥10 closes, so the proposal's own `n≥10` condition fails on the
dimension it cared about; the ATR dimension is confounded (every low-ATR entry is
from Sep-early Oct, the period when the book was winning, so the "bucket" is a
calendar split, not a tape state). Under n=26 and SE ≈ 0.23R per bucket this is
unresolvable by construction. No regime gate is filed.

**Falsifier:** ≥10 closes in a single SPY-distance bucket, accumulated across a tape
regime the current sample does not contain, showing that bucket ≥0.25R worse than
the best with a CI excluding zero.

## 25. "YOLO's flat capture is an exit-timing problem: publish exit_reason, MFE-at-exit and post-exit run-on, then trail the exit (three pending items, 2026-11-03 / 11-05 / 11-06)"
**VERDICT: MEASURED 2026-11-09, THE FALSIFIER FIRED. The exit-timing family is
CLOSED. Do not re-propose an exit change on YOLO without overturning these two
measurements.** Full evidence: `reports/exit_attribution_2026-11-09.md`; probes
`probes/post_exit_runon.py` and `probes/replay_trail_full.py`.

1. **Exit-reason split (47 closes, live).** target 8 → **+16.66R**; stop 8 →
   **−8.27R**; market (LLM close) 26 → **−1.24R**; NULL (pre-telemetry broker
   exits) 5 → **−5.90R**. The book's entire +1.24R is eight target hits. The 26
   discretionary closes, 55% of all closes, net −1.24R for the lot (avg −0.048R):
   the LLM's exit judgement is worth zero in aggregate. There is **no `time`
   exit in this book at all**: the reasons are stop / target / market / NULL.
2. **Post-exit run-on (first 5 five-min RAW bars after the fill, in R).** All 47
   measurable: median **+0.09R**. Market exits n=26 median **+0.04R**; target
   exits n=8 +0.12R; stop exits n=8 +0.13R; **MFE≥1R cohort n=14 median +0.07R**
   with only 1 of 14 reaching +0.5R. The proposal's own falsifier was "time exits
   under 40% AND the 1R cohort's median run-on below 0.5R" → both conditions hold,
   by a factor of seven to fourteen. After these exits print, the tape offers
   nothing: the exits are not early, they are on time.
3. **Trailing-stop replay (full position, 0.25R–1.5R, same 47 entries, bar path,
   no intra-bar look-ahead).** ΣR: base +1.34, 0.25R +3.26, 0.35R +1.79, 0.50R
   −0.99, 0.75R −3.77, 1.00R +0.61, 1.50R +1.80. Best cell = **+0.041R/trade**
   against a 95% CI half-width of **±0.29R** on the per-trade delta: the effect is
   one seventh of its own noise. The drop-top-2 test passes (+4.81R on the
   remaining 45) but the pre-registered criterion was the CI, and it fails. The
   response curve also flips sign twice across adjacent fractions (+1.92, +0.45,
   −2.33, −5.12, −0.74, +0.45), which is the signature of a threshold
   coincidence, not a mechanism.

**Falsifier (for anyone re-opening this):** show a cohort where median post-exit
run-on is ≥0.5R on the trades that reached 1R, or a trail fraction that beats the
current exit by more than the per-trade delta CI at n≥60. An argument from the
capture ratio alone is not evidence: capture 0.037 is exactly what a book with a
0.31R median excursion and a 1.0R stop SHOULD produce.

## 26. "DAILY: shorten the ORB target from rr_multiple 1.5 to 1.0 (median MFE 0.293R, capture −0.399, 0/7 trades reaching 1R)"
**VERDICT: RETIRED 2026-11-09, MISATTRIBUTED. The statistics are the DAILY
ACCOUNT's, not the DAILY ORB's, and the knob belongs to the ORB.** Do not
re-propose "tune DAILY rr_multiple" on account-level numbers.

Recomputed from the live DB: the **daily account** has 7 closed trades and they
reproduce the quoted figures exactly (n=7, avgR −0.099, medMFE 0.293, capture
−0.399, 0/7 ≥1R). But those 7 rows are **1 daily_orb trade + 6 mr_rsi2 trades**:

| sleeve | n | ΣR | avgR | med MFE | capture |
|---|---|---|---|---|---|
| daily ACCOUNT | 7 | −0.70 | −0.099 | 0.293 | −0.399 |
| daily_orb only | **1** | +0.21 | +0.212 | 0.356 | +0.596 |
| mr_rsi2 only | 6 | −0.91 | −0.151 | 0.228 | −0.654 |

`DAILY['rr_multiple']` is read by the ORB only; `mr_run.py` uses `MR` geometry
(2.5 ATR stop, 4 ATR outer cap, close-above-SMA5 rule exit). So the proposal
would have retuned the ORB's target on a book that is 86% a different strategy
with a 6.5x wider median stop. The ORB itself is n=1 (+0.21R, MFE 0.356R, stop
0.385 ATR) and carries no information about its target distance.

**Consequence for the daily account:** the sleeve worth reviewing there is
mr_rsi2, and its geometry is the fragile one the skill warns about: avg win
+0.26R against avg loss −0.57R is a 0.46:1 payoff that needs a **68.2%** win rate
to break even, and live it is 50% on n=6. That is not a defect yet (n=6, CI
±0.385R), but any future "fix the MR exits" proposal must raise the payoff
geometry, not the win rate.

**Falsifier:** if the account-level book ever exceeds 15 ORB-only closes and the
ORB-only median MFE is still under 0.7R at the current 1.5 setting, the target
question is genuinely open, for the ORB, on ORB rows.

## 27. "The portfolio sleeve is dead on arrival: two runs, zero trades (the weekly_pullback failure mode repeating)"

**VERDICT: MEASURED 2026-11-16, FALSE. The trigger is live; both runs were normal
no-setup days.** Do not declare this sleeve dead on a run of empty scans, and do
not widen its band on that basis. Evidence: `reports/portfolio_trigger_2026-11-16.md`.

Replaying the sleeve's own `_signal` over 948 daily bars x 14 universe symbols
(2022-11-18 .. 2026-11-13): **1,828 signals over 13,272 symbol-days (13.8%)**, and
**809 of 948 trading days (85.3%) produced at least one setup**. Per-symbol rates
run 10.3% (SLV) to 17.9% (XLE, XLB). The two empty live runs were days when nothing
closed inside the band: on 2026-11-12 no symbol qualified at the close either, and
on 2026-11-13 XLE closed **2 cents above its SMA50 (64.93 vs 64.9108, +0.01 ATR)**,
which the close-based rule counts and the 15:45 scan could not see.

This is not settled #15. That verdict covered a sleeve whose trigger almost never
coincided with a tradeable price and which then applied an LLM veto (10
evaluations, 0 trades, lifetime). This sleeve has no veto and an 85%-of-days
trigger. Its money problem, if any, is the entry edge, not the signal's existence.

**Falsifier:** the sleeve is genuinely dead if **10 consecutive scheduled runs**
report zero setups while a close-based replay of those same days finds >= 1
setup. That is a broken scan path (stale bars, wrong universe, bad clock gate),
not a rare rule.

## 28. "The portfolio sleeve trades a different rule than the lab measured, because it evaluates a close-based signal 15 minutes early"

**VERDICT: MEASURED 2026-11-16, REAL BUT BOUNDED. No timing change deployed.**
Evidence: `reports/portfolio_trigger_2026-11-16.md`.

The champion was measured on the 16:00 ET close with fills at the NEXT open. The
live job runs at 20:45 UTC (15:45 ET) and treats the in-progress daily bar as the
close, so both the signal and the fill are 15 minutes early. One live setup was
lost to it (XLE, 2026-11-13, dist +0.01 ATR).

Size of the divergence, measured on every 5-minute day the free IEX tier serves
(14 symbols, 81 symbol-days): **0 signal flips**. The final-15-minute move is
median **0.019 ATR**, p90 0.095, max 0.230 (n=39 symbol-days), so only a signal
sitting within about 0.02 ATR of a band edge can flip. That is small enough that
it cannot be shown to change the measured edge, and 81 symbol-days cannot bound
the flip rate tightly either. Reporting the number is the point: the gap is now
measured rather than assumed harmless.

Why no change: moving the scan after the close (21:05 UTC) would match the lab's
signal convention but swap the fill convention from "same-day 15:45 market" to
"next open", adding an overnight gap to every entry on a multi-week strategy. That
is a different system needing its own fill-convention study, not a bug fix.

**Falsifier:** if a longer 5-minute history shows **>= 5% of signals flipping**
between 15:45 and the close, or a live run misses a setup whose `dist_atr` was
**> 0.05 ATR** at scan time, the after-close variant gets its own study.

## 29. "The portfolio sleeve's two -1R stops prove it should not buy pullbacks while SPY is below its 200d"

**VERDICT: MEASURED 2026-11-23, REFUTED AND MEASURABLY BACKWARDS. Do not
re-propose a market-trend gate for the portfolio sleeve without overturning these
numbers.** Both of the sleeve's first two live closes were -1R stops (XLB -1.042R,
XLF -1.001R) entered with SPY 7.2% below its 20d, VIX 26, breadth 9%. The story
writes itself and it is wrong.

Replaying `portfolio_run._signal` (the live code path) over 14 ETFs x 1,590 daily
bars, 2020-07-27 to 2026-11-20, next-open fill, 1bp adverse slippage, stop 1.5
ATR / target 2.5 ATR / 30 sessions: **720 trades**.

| regime at signal close | n | sumR | avgR | CI95 | win% |
|---|---|---|---|---|---|
| SPY ABOVE its 200d | 535 | +36.21 | +0.068 | [-0.043, +0.178] | 43.2 |
| SPY BELOW its 200d | 117 | +25.01 | **+0.214** | [-0.050, +0.478] | 45.3 |

Difference (above minus below): **-0.146R**, Welch t=-1.00, CI [-0.432, +0.140].
SPY was below its 200d on 276 of 1,391 sessions (19.8%) and those sessions produced
34% of the sleeve's measured R. A "only trade above the 200d" gate would cut 26% of
the trades and **+25R of the +74R measured**.

Why the intuition fails: the entry already requires the SYMBOL above its own 50d
SMA, which is the trend filter that matters at the level the trade is taken.
"SPY below its 200d" describes a tape where sector rotation (healthcare, staples,
bonds) is where pullbacks pay, not a tape where pullbacks fail.

Also settled here: two consecutive -1R stops at a 43% win rate is a ~33% coin
flip, so the live 0/2 is unremarkable rather than diagnostic.

**Falsifier:** a re-run on a longer window that puts the below-200d bucket at
avgR < 0 with a CI excluding zero would reopen it. One index gate remains
untested and is NOT covered by this verdict: a per-symbol 200d filter (this test
gated on SPY only).

## 30. "champion_weekly.json changed (band 1.5 / hold 20), so the live sleeve is stale and should switch"

**VERDICT: MEASURED 2026-11-23, NO SWITCH. The deployed config is the better one
on the only ranking the lab trusts (min(A,B)).** The lab re-ranked on 2026-11-18
and its champion file now differs from the deployed parameters. Both configs pass
the gate:

| config | IS sumR (n) | A sumR (n) | B sumR (n) | B expR | min(A,B) |
|---|---|---|---|---|---|
| **deployed** band 1.0, hold 30 | +55.31 (494) | +28.24 (89) | **+9.89 (77)** | +0.1285 | **+9.89** |
| lab champion band 1.5, hold 20 | +64.29 (587) | +40.70 (111) | +5.39 (92) | +0.0586 | +5.39 |

The champion's edge is in-sample: +9R more IS, -4.5R less on the 2026 hold-out.
Ranking by pooled OOS would pick whichever config caught one regime hardest, which
the lab's own rule forbids.

Recorded caveat: my independent replay of the deployed rule on free-tier bars gives
2026 **+0.004R over 104 trades**, versus the lab's +0.1285R over 77. Fill convention
(lab measures the stop from the fill, the live rule from the signal close), window
start (2020-07 vs 2018-11) and slot capping all differ. The honest range for the
sleeve's 2026 expectancy is [0.00, +0.13]R/trade with a CI spanning zero. That
argues for keeping the sleeve's size, not for changing its config.

**Falsifier:** if a like-for-like replay (same window, same fill convention) puts
the deployed config below the champion on BOTH halves, the switch is real.

## 31. "The VIX number in every bot prompt is the VIX index"

**VERDICT: REFUTED 2026-11-30. It is VIXY's adjusted ETF price, and has been since
2026-11-20 14:31.** `market_ctx._vix` prefers the CBOE JSON and falls back to VIXY;
CBOE returned HTTP 403 on every call from 2026-11-20 (14 logged failures on 11-20,
14 on 11-23, 13 on 11-24, 15 on 11-25, 7 on 11-27), so `vix_source='vixy'` and the
"VIX 21.4" in the digest is exactly VIXY's 2026-11-27 close. No substitute index is
reachable from the container (FRED VIXCLS read timeout, stooq 404, Yahoo 429, all
with working TLS). The level test (`vix >= 28`) is therefore a dollar line on a
split- and decay-adjusted ETF series: it is true on 1,402 of 1,594 session-days
since 2020-07 (88.0%) and its scale drifts with every reverse split (range 16.02 to
2,078), so it has no stable meaning as a VIX threshold.

Deployed: the human regime text names the source ("VIX 21.4 (VIXY proxy, -6.3% 5d)"),
v1.6.11. NOT deployed: removing the level branch (that is loosening a volatility
gate) or replacing it with a percentile (needs the real index to validate against).
Note the impact ceiling: `vol_spike` is prompt context only - nothing in
`guards.py` or the run scripts branches on it.

**Falsifier:** a reachable index series reappearing (CBOE restored or a paid feed)
reopens the threshold question; the text fix un-does itself automatically when
`vix_source` returns `cboe`.

## 32. "Cutting YOLO's max_concurrent_positions from 4 to 3 caps correlated exposure"

**VERDICT: MEASURED 2026-11-30, NO. A slot cap is a position-count cap, not a
factor cap.** YOLO's live book (XLP + XLU + TLT, all bought in the same risk-off
bid) has pairwise 30-day daily-return correlations of +0.63 / +0.46 / +0.40, mean
**+0.50**, which by N_eff = k/(1 + (k-1)rho) is **1.51 independent bets out of 3
slots** (+0.44 / 1.60 at 60d). The 18-symbol universe's mean pairwise rho is +0.42,
so the book is more concentrated than a random 3-name draw. Three correlated 2%-risk
positions is ~3% of equity on one macro bet, not three independent 2% bets.

The 2026-11-25 auto-apply (4 -> 3) therefore stands as a reversible exposure cut and
nothing more; it must not be cited as having addressed correlation. A correlation
gate is NOT deployed - it needs a replay of the concurrent-entry clustering on the
55 closed entries, which does not exist yet.

**Falsifier:** replay the 55 entries with a correlation-aware cap; if R and max
drawdown are no better than the slot cap alone, slot count is not the lever and
this item closes.

## 33. "The three accounts beat SPY buy-and-hold by 3.5-5.6 points, so the system has an edge"

**VERDICT: REFUTED 2026-12-07. It is exposure, not alpha.** Time-weighted gross
notional over starting equity, measured over each account's own live window:

| account | return | SPY, same window | delta | exposure | beta predicted | excess |
|---|---|---|---|---|---|---|
| daily | -0.48% | -4.39% | +3.91pp | 3.3% | -0.14% | **-0.34pp** |
| weekly | +0.86% | -1.61% | +2.47pp | 35.9% | -0.58% | **+1.44pp** (n=4) |
| yolo | -0.75% | -4.28% | +3.53pp | 17.4% | -0.75% | **-0.00pp** |

YOLO's whole result is its market exposure: 17.4% x -4.28% = -0.75% predicted, and
it returned -0.75%. The daily account lost 0.34pp against its own exposure. In the
opposite tape the same books would have "underperformed by 3-4pp" while doing nothing
wrong. The digest now prints this table every week (`== VS SPY + EXPOSURE + RISK $ ==`).

**Part 2, how to read the two ledgers.** YOLO's R ledger is POSITIVE (+3.01R over 59
closes) while its dollar ledger is NEGATIVE (-$89.17), and both are indistinguishable
from zero. Mechanism: risk per trade ran $2.94-$52.24 (median $9.27 = 0.093% of a
$10k account, 22x below the 2% cap) and that size is uncorrelated with outcome
(Spearman risk$ vs R = -0.017, notional vs R = -0.235, n=59). Losers averaged $17.64
of loss per R against winners' $12.55 of gain per R, so the dollar sign flipped on
sizing noise, not on a change in the edge. At the same +3.01R and 2% risk the ledger
would have been +$602 (+6.0%) inside a +/-34% band, which is exactly why size stays
small until the CI clears zero.

**Falsifier:** a month with materially higher exposure that still produces positive
excess (above +2pp) would show the books add something over beta; re-measure then.

## 34. "daily_breakout has not traded in two weeks, so its scan is broken" and "mr_rsi2 trades far less often than its own rule"

**VERDICT: BOTH REFUTED 2026-12-07.**

`daily_breakout` is alive: `breakout.log` prints "no 20-day-high closes across 14
symbols; closest: TLT -0.22%, XLP -1.28%, XLU -1.79%", so one session came within
0.22% of a signal. In an 82%-bearish tape with SPY below its 20d and 200d a 20-day-high
trigger is legitimately near-silent. The pre-registered falsifier (10 runs with no
signal while a replay finds one) did NOT fire.

`mr_rsi2` shows no drift: replaying `mr_run.signal()` over the 18-symbol universe on
real daily closes from 2026-09-21 gives **20 rule-signal symbol-days = 8 distinct dip
episodes** against **9 live entries**. The rule is simply rare (0.8 episodes/week).
One episode was vetoed by the advisor (XLY 11-16 and 11-17); the rule's own exit
(close > SMA5) would have booked **+0.37R** on 11-18 (entry 117.15, exit 119.19, stop
111.65). n=1: an illustration, not evidence against the veto.

**Falsifier:** a replay window where rule-signal episodes exceed live entries plus
vetoes would reopen the drift question.

## 35. "WEEKLY runs a 1.94-ATR stop against a configured 1.0, so the sleeve is not trading its own rule" and "stop distance needs new instrumentation"

**VERDICT: FALSIFIED 2026-12-14. The stop geometry is exact; the METRIC was
reading a stale ATR.** Both `r_telemetry.stop_atr` (the digest's
`median_stop_atr`) and `yolo_run._stop_atr_ratio` (the live `min_stop_atr=1.0`
gate) call `client.bars(limit=60, start=entry-120d, end=entry+2d)`. With `start`
set, the free IEX tier returns bars ascending and truncates to the FIRST `limit`
bars of the window, so 60 bars over a 122-day window is the OLDEST 60: an ATR
measured ~25 sessions BEFORE the trade (caught by recomputing with a window that
reaches the entry day).

Recomputed against real bars, n=17 across both fixed-geometry sleeves:

| sleeve | designed stop | stored median | recomputed median | per-trade ratio |
|---|---|---|---|---|
| portfolio_pullback | 1.5 ATR | 1.942 | **1.510** | 1.001 (0.99-1.03) |
| mr_rsi2 | 2.5 ATR | 2.743 | **2.497** | 0.999 |

The digest's 1.94 was a stale-window artifact and the "configured 1.0" it was
compared with is the dead `weekly_pullback` knob (`config.WEEKLY`), not the live
sleeve's 1.5. Both sleeves place the stop exactly at their design distance.

Impact of the same bug on the live gate, bounded: 24 gate-era YOLO entries
recompute to a true `stop_atr` of 1.073 minimum against the 1.0 floor, so **no
entry would have been rejected differently**; the stored reading is biased high
while ATR rises (median 1.583 stored vs 1.514 true, n=56), i.e. the gate read
lenient, never strict. The live evidence that motivated the gate (sub-1.0-ATR
entries) is the 5 earliest trades (2026-09-08..10, ids 2-6, no `entry_time`);
the 7,801-entry mechanical sweep that sets the 1.0 level is unaffected.

Fixed in v1.6.12: `alpaca_rest.bars()` over-requests for a bounded
(`start`+`end`) window too and slices the tail back to `limit`; start-only
callers (`market_ctx` 5Min, the `daily_run` ORB window) are deliberately
unchanged. `tests/test_bars_window.py` pins all three paths. All 74 closed
trades' `stop_atr` were recomputed from real bars (backup:
`/data/trading/backups/stop_atr_pre_2026-12-14.json`).

**Falsifier:** a per-trade recompute on a fresh window that returns a
realized/configured ratio outside 0.95-1.05 on either sleeve would re-open the
geometry question; a pre-fix digest row reproducing 1.94 against a fixed-ATR
window would mean the window is still truncated.

## 36. "Audit MIN_NET_RR at its live 0.5: a floor that requires a 66.7% hit rate while the books run 40-46%"

**VERDICT: CLOSED 2026-12-14 by its own falsifier. The floor is inert.** The
proposal's falsifier was "fewer than 5 of the last 60 closes have entry net RR
below 1.0". Measured over all 89 trades ever recorded: minimum `rr_planned` is
**1.5** (daily_orb), mr_rsi2 1.6, portfolio_pullback 1.667, yolo 1.78 to 2.27
(3 rows NULL). Zero trades with a planned net RR below 1.0, and no event in the
whole history mentions the gate rejecting anything. The break-even-hit-rate
argument describes a band this book has never traded. MIN_NET_RR stays at 0.5;
no size, entry or target change follows from it.

**Falsifier:** the first trade or reported rejection anywhere below a planned
1.0 net RR reopens the band question with a real population.

---

Settled findings are also mirrored at
`/data/trading/strategy_proposals_closed.md` inside the `hermes-trader`
container — that volume copy is the one the nightly routine reads.

