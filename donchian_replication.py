#!/usr/bin/env python3
"""
1:1 replication of the StatOasis study
"Donchian Channel: What It Is, How to Trade It, and 900 Backtests on 15 Markets"
https://statoasis.com/overfit/research/donchian-channel

Usage
-----
  python donchian_replication.py --selftest
      Verifies the fast engine against an independent bar-by-bar engine,
      checks causality (no look-ahead), then runs on synthetic data.

  python donchian_replication.py --data-dir ./data
      Expects one CSV per market: SPY.csv QQQ.csv IWM.csv DIA.csv ES.csv NQ.csv
      YM.csv GC.csv NG.csv RB.csv ZN.csv ZW.csv SB.csv 6E.csv 6J.csv
      Columns (case-insensitive): time/date, open, high, low, close.
      The study used TradingView exports; futures back-adjusted (additive).
      Missing markets are skipped (the claim counts then won't line up).

Spec implemented (all taken from the page)
------------------------------------------
Channel      upper = highest high of N bars, lower = lowest low, mid = average.
             The current bar is inside its own window, so a signal compares the
             close at t with the line as it stood at t-1.
Execution    v2: signal at the close, fill at the NEXT open. Channel exits are
             decided at a close and fill at the next open.
Trend        long: close > prior upper; short: close < prior lower.
  exits      same   : opposite line of the same N channel
             fast   : opposite line of faster channel (10/5, 20/10, 55/20,
                      100/50, 200/100)
             mid    : close crosses the mid line (of the N channel)
             time20 : sell 20 bars after entry
Fade         long: close < prior lower; short: close > prior upper.
  exits      mid    : close crosses back over mid line
             time5  : 5 bars after entry
Sizing       $35,000 in whole ETF shares, or one futures contract. No
             compounding, no stop, frictionless. One position at a time; a
             signal while a position is open (incl. the bar the exit is
             ordered) is ignored. A position still open on the last bar is
             discarded.
Window       entries 2004-01-02 .. 2026-08-20; channels warm up on prior bars.
Control      100 seeded random-entry runs per variant (base seed 20260803):
             same number of entry signals at random closes, same side, same
             exit, same one-position rule. Scored on average trade and profit
             per bar held; "beat" = above the 95th percentile of the 100 runs.
Drift        "with the drift" = long if the market's buy-and-hold over the
             window made money, short otherwise (hindsight, as in the study).

Judgement calls where the page is silent (flagged so you can change them)
--------------------------------------------------------------------------
 * Random-run signal count = number of RAW entry signals of the variant in the
   window (before the one-position filter).
 * Exit may trigger on the fill bar's own close (t >= fill bar).
 * Time exit fills at the open K bars after the entry fill.
 * Ret/DD = net profit / max closed-trade drawdown in $.
 * Costs: the page's "engine cost schedule" is not specified, so only the
   frictionless headline is reproduced.
"""
import argparse
import os
import sys
import math
import numpy as np
import pandas as pd

START, END = "2004-01-02", "2026-08-20"
CAPITAL = 35_000
BASE_SEED = 20260803
N_RANDOM = 100
LENGTHS = [10, 20, 55, 100, 200]
FASTER = {10: 5, 20: 10, 55: 20, 100: 50, 200: 100}
MIN_TRADES = 50

STOCK_INDEX = ["SPY", "QQQ", "IWM", "DIA", "ES", "NQ", "YM"]
OTHER = ["GC", "NG", "RB", "ZN", "ZW", "SB", "6E", "6J"]
ALL_MARKETS = STOCK_INDEX + OTHER
ETFS = {"SPY", "QQQ", "IWM", "DIA"}
# $ per 1.0 price point, one contract. VERIFY against how your data is quoted.
POINT_VALUE = {
    "ES": 50, "NQ": 20, "YM": 5, "GC": 100, "NG": 10_000, "RB": 42_000,
    "ZN": 1_000, "ZW": 50, "SB": 1_120, "6E": 125_000, "6J": 12_500_000,
}
# (family, exit kind)
RULES = [("trend", "same"), ("trend", "fast"), ("trend", "mid"),
         ("trend", "time20"), ("fade", "mid"), ("fade", "time5")]
TIME_BARS = {"time20": 20, "time5": 5}


# ----------------------------------------------------------------- data ----
def load_csv(path):
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    tcol = next((c for c in ("time", "date", "datetime", "timestamp") if c in df.columns), None)
    if tcol is None:
        raise ValueError(f"{path}: no time/date column")
    t = df[tcol]
    if pd.api.types.is_numeric_dtype(t):
        unit = "ms" if t.iloc[0] > 1e11 else "s"
        dt = pd.to_datetime(t, unit=unit, utc=True)
    else:
        dt = pd.to_datetime(t, utc=True, errors="coerce")
    dt = dt.dt.tz_localize(None).dt.normalize()
    out = pd.DataFrame({"date": dt, "open": df["open"], "high": df["high"],
                        "low": df["low"], "close": df["close"]}).dropna()
    out = out.drop_duplicates("date").sort_values("date").reset_index(drop=True)
    return out


def synthetic_market(seed, drift, n_start="2002-01-01", n_end="2026-08-20"):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(n_start, n_end)
    n = len(dates)
    ret = rng.normal(drift / 252, 0.012, n)
    close = 100 * np.exp(np.cumsum(ret))
    gap = rng.normal(0, 0.003, n)
    open_ = np.r_[close[0], close[:-1]] * np.exp(gap)
    hi = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.004, n)))
    lo = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.004, n)))
    return pd.DataFrame({"date": dates, "open": open_, "high": hi, "low": lo, "close": close})


# --------------------------------------------------------------- engine ----
class Market:
    def __init__(self, sym, df):
        self.sym = sym
        self.o = df["open"].to_numpy(float)
        self.h = df["high"].to_numpy(float)
        self.l = df["low"].to_numpy(float)
        self.c = df["close"].to_numpy(float)
        self.dates = df["date"].to_numpy()
        self.n = len(df)
        d = pd.DatetimeIndex(df["date"])
        self.win = (d >= START) & (d <= END)
        self.win = np.asarray(self.win)
        self._ch = {}
        idx = np.flatnonzero(self.win)
        if len(idx) == 0:
            raise ValueError(f"{sym}: no bars in window {START}..{END}")
        self.i0, self.i1 = idx[0], idx[-1]

    def channel(self, N):
        """Prior-bar upper / lower / mid (value as of close of t-1)."""
        if N not in self._ch:
            up = pd.Series(self.h).rolling(N).max().shift(1).to_numpy()
            lo = pd.Series(self.l).rolling(N).min().shift(1).to_numpy()
            self._ch[N] = (up, lo, (up + lo) / 2.0)
        return self._ch[N]

    def qty(self, entry_open):
        if self.sym in ETFS:
            return np.floor(CAPITAL / entry_open)
        return np.full_like(entry_open, float(POINT_VALUE[self.sym]))

    def buy_hold(self):
        i0, i1 = self.i0, self.i1
        q = self.qty(np.array([self.o[i0]]))[0]
        return q * (self.c[i1] - self.o[i0])


def entry_signals(m, family, side, N):
    up, lo, _ = m.channel(N)
    c = m.c
    with np.errstate(invalid="ignore"):
        if family == "trend":
            cond = (c > up) if side == 1 else (c < lo)
        else:
            cond = (c < lo) if side == 1 else (c > up)
    cond = cond & m.win
    cond[m.n - 1:] = False                      # need a next bar to fill
    return np.flatnonzero(cond)


def exit_decision_bar(m, family, kind, side, N):
    """exit_dec[f] = bar index whose close triggers the exit for a position
    filled at bar f (n = never). Exit fills at open of exit_dec+1."""
    n = m.n
    c = m.c
    if kind in TIME_BARS:
        K = TIME_BARS[kind]
        dec = np.arange(n) + K - 1
        dec[dec >= n] = n
        return dec
    if kind == "same":
        up, lo, _ = m.channel(N)
    elif kind == "fast":
        up, lo, _ = m.channel(FASTER[N])
    else:  # mid
        _, _, mid = m.channel(N)
    with np.errstate(invalid="ignore"):
        if kind in ("same", "fast"):
            cond = (c < lo) if side == 1 else (c > up)   # trend exits only
        else:
            if family == "trend":
                cond = (c < mid) if side == 1 else (c > mid)
            else:  # fade: cross back over mid toward the other side
                cond = (c > mid) if side == 1 else (c < mid)
    idx = np.where(cond, np.arange(n), n)
    return np.minimum.accumulate(idx[::-1])[::-1]


def simulate(sigs, exit_dec, n):
    """One-position-at-a-time. Returns arrays (fill_idx, exit_fill_idx)."""
    f_list, x_list = [], []
    free = -1
    for s in sigs:
        if s <= free:
            continue
        f = s + 1
        d = exit_dec[f]
        if d >= n - 1:        # exit fill would fall past the data: discard
            break
        f_list.append(f)
        x_list.append(d + 1)
        free = d
    return np.array(f_list, dtype=int), np.array(x_list, dtype=int)


def trade_stats(m, f, x, side):
    if len(f) == 0:
        return dict(trades=0, net=0.0, avg=np.nan, ppb=np.nan, win=np.nan,
                    pf=np.nan, retdd=np.nan, bpt=np.nan)
    eo = m.o[f]
    pnl = side * (m.o[x] - eo) * m.qty(eo)
    net = pnl.sum()
    bars = (x - f).sum()
    gw, gl = pnl[pnl > 0].sum(), -pnl[pnl < 0].sum()
    eq = np.r_[0.0, np.cumsum(pnl)]
    dd = (np.maximum.accumulate(eq) - eq).max()
    return dict(trades=len(f), net=net, avg=net / len(f), ppb=net / bars,
                win=(pnl > 0).mean(), pf=(gw / gl) if gl > 0 else np.inf,
                retdd=(net / dd) if dd > 0 else np.inf, bpt=bars / len(f))


def run_market(m, mi, progress=True):
    bh = m.buy_hold()
    drift_side = 1 if bh > 0 else -1
    elig = np.flatnonzero(m.win)
    elig = elig[elig <= m.n - 2]
    rows = []
    vi = 0
    for family, kind in RULES:
        for N in LENGTHS:
            for side in (1, -1):
                sigs = entry_signals(m, family, side, N)
                dec = exit_decision_bar(m, family, kind, side, N)
                f, x = simulate(sigs, dec, m.n)
                st = trade_stats(m, f, x, side)
                p95_avg = p95_ppb = np.nan
                if len(sigs) > 0:
                    rng = np.random.default_rng([BASE_SEED, mi, vi])
                    ra, rp = [], []
                    k = min(len(sigs), len(elig))
                    for _ in range(N_RANDOM):
                        rs = np.sort(rng.choice(elig, k, replace=False))
                        rf, rx = simulate(rs, dec, m.n)
                        rst = trade_stats(m, rf, rx, side)
                        ra.append(rst["avg"]); rp.append(rst["ppb"])
                    if not np.all(np.isnan(ra)):
                        p95_avg = np.nanpercentile(ra, 95)
                        p95_ppb = np.nanpercentile(rp, 95)
                beat_avg = bool(st["trades"] > 0 and st["avg"] > p95_avg)
                beat_ppb = bool(st["trades"] > 0 and st["ppb"] > p95_ppb)
                rows.append(dict(
                    market=m.sym, family=family, exit=kind, N=N, side=side,
                    with_drift=(side == drift_side), buyhold=bh,
                    raw_signals=len(sigs), made_money=st["net"] > 0,
                    thin=st["trades"] < MIN_TRADES, p95_avg=p95_avg,
                    p95_ppb=p95_ppb, beat_avg=beat_avg, beat_ppb=beat_ppb, **st))
                vi += 1
    return rows


# ---------------------------------------------- independent reference -----
def naive_trades(m, family, kind, side, N):
    """Bar-by-bar state machine with no precomputation. Used only to verify
    the fast engine."""
    n, o, h, l, c = m.n, m.o, m.h, m.l, m.c
    M = FASTER[N] if kind == "fast" else N

    def hi(t, w):  # highest high of the w bars before t
        return h[t - w:t].max() if t - w >= 0 else np.nan

    def lo_(t, w):
        return l[t - w:t].min() if t - w >= 0 else np.nan

    trades = []
    pos_f = None
    pend_entry = None
    pend_exit = False
    for t in range(n):
        if pend_entry == t:
            pos_f, pend_entry = t, None
        if pend_exit:
            trades.append((pos_f, t))
            pos_f, pend_exit = None, False
        # decisions at close t
        if pos_f is not None:
            if kind in TIME_BARS:
                trig = (t - pos_f) == TIME_BARS[kind] - 1
            elif kind in ("same", "fast"):
                trig = (c[t] < lo_(t, M)) if side == 1 else (c[t] > hi(t, M))
            else:
                mid = (hi(t, N) + lo_(t, N)) / 2
                if family == "trend":
                    trig = (c[t] < mid) if side == 1 else (c[t] > mid)
                else:
                    trig = (c[t] > mid) if side == 1 else (c[t] < mid)
            if trig:
                pend_exit = True
        elif pend_entry is None and m.win[t] and t <= n - 2:
            u, lw = hi(t, N), lo_(t, N)
            if family == "trend":
                sig = (c[t] > u) if side == 1 else (c[t] < lw)
            else:
                sig = (c[t] < lw) if side == 1 else (c[t] > u)
            if sig:
                pend_entry = t + 1
    return trades


def selftest():
    print("== Self-test 1: fast engine vs independent bar-by-bar engine")
    df = synthetic_market(7, 0.05, "2003-01-01", "2012-12-31")
    global START, END
    saved = (START, END)
    START, END = "2004-01-02", "2012-12-31"
    m = Market("SPY", df)
    bad = 0
    checked = 0
    for family, kind in RULES:
        for N in LENGTHS:
            for side in (1, -1):
                a = naive_trades(m, family, kind, side, N)
                sigs = entry_signals(m, family, side, N)
                dec = exit_decision_bar(m, family, kind, side, N)
                f, x = simulate(sigs, dec, m.n)
                b = list(zip(f.tolist(), x.tolist()))
                checked += 1
                if a != b:
                    bad += 1
                    print("  MISMATCH", family, kind, N, side, len(a), len(b))
    print(f"  {checked} variants compared, {bad} mismatches")
    assert bad == 0

    print("== Self-test 2: causality (truncate future, closed trades unchanged)")
    cut = m.n - 400
    df2 = df.iloc[:cut].copy()
    m2 = Market("SPY", df2)
    for family, kind in RULES:
        for N in (20, 55):
            for side in (1, -1):
                f1, x1 = simulate(entry_signals(m, family, side, N),
                                  exit_decision_bar(m, family, kind, side, N), m.n)
                f2, x2 = simulate(entry_signals(m2, family, side, N),
                                  exit_decision_bar(m2, family, kind, side, N), m2.n)
                t1 = [(a, b) for a, b in zip(f1, x1) if b < cut - 1]
                t2 = [(a, b) for a, b in zip(f2, x2) if b < cut - 1]
                assert t1 == t2, (family, kind, N, side)
    print("  OK: no look-ahead")

    print("== Self-test 3: hand-checkable example")
    d = pd.bdate_range("2004-01-02", periods=8)
    hh = [10, 10, 10, 10, 12, 13, 12, 9]
    ll = [9, 9, 9, 9, 10, 11, 8, 7]
    cc = [9.5, 9.5, 9.5, 9.5, 11.5, 12.5, 8.5, 7.5]
    oo = [9.5, 9.5, 9.5, 9.5, 10.5, 12.0, 12.4, 8.2]
    mini = Market("ES", pd.DataFrame({"date": d, "open": oo, "high": hh, "low": ll, "close": cc}))
    # N=3 trend long, exit: close < prior 3-bar low
    sigs = entry_signals(mini, "trend", 1, 3)
    dec = exit_decision_bar(mini, "trend", "same", 1, 3)
    f, x = simulate(sigs, dec, mini.n)
    print(f"  signals at bars {sigs.tolist()}, fills {f.tolist()}, exit fills {x.tolist()}")
    # bar4 close 11.5 > prior 3-bar high (10) -> fill open bar5 = 12.0 ;
    # bar6 close 8.5 < prior 3-bar low (10) -> fill open bar7 = 8.2
    assert f.tolist() == [5] and x.tolist() == [7]
    print("  OK: signal bar 4 -> fill bar 5 @12.0, exit decided bar 6 -> fill bar 7 @8.2")
    START, END = saved
    print("All self-tests passed.\n")


# --------------------------------------------------------------- report ----
CLAIMS = {
    "trend_with": (283, 300), "trend_against": (43, 300),
    "idx_long": (131, 140), "idx_short": (0, 140),
    "beat_ppb_all": (111, 900), "beat_avg_all": (260, 900),
    "idx_long_beat_ppb": (3, 140), "idx_short_beat_ppb": (0, 140),
    "oth_with_made": (152, 160), "oth_with_beat_ppb": (40, 160),
    "oth_against_made": (43, 160), "oth_against_beat_ppb": (21, 160),
    "fade_idx_long_made": (67, 70), "fade_idx_long_beat_ppb": (15, 70),
    "fade_idx_short_made": (8, 70), "fade_idx_short_beat_ppb": (16, 70),
    "thin_clear": (495, 900),
}


def cnt(df, col):
    return int(df[col].sum()), len(df)


def report(res, out_md):
    L = []
    P = L.append
    nm = res["market"].nunique()
    P(f"# Donchian replication: {len(res)} variants on {nm} markets\n")
    P(f"Window {START} .. {END}. Frictionless. Random control: {N_RANDOM} runs/variant, seed {BASE_SEED}.\n")

    tr = res[res.family == "trend"]
    fd = res[res.family == "fade"]
    idx = tr[tr.market.isin(STOCK_INDEX)]
    oth = tr[~tr.market.isin(STOCK_INDEX)]
    fidx = fd[fd.market.isin(STOCK_INDEX)]

    def pair(label, key, got):
        c = CLAIMS[key]
        return f"| {label} | {c[0]} / {c[1]} | {got[0]} / {got[1]} |"

    P("## Headline claims: page vs this run\n")
    P("| Claim | Page | This run |")
    P("|---|---|---|")
    P(pair("Trend with drift made money", "trend_with", cnt(tr[tr.with_drift], "made_money")))
    P(pair("Trend against drift made money", "trend_against", cnt(tr[~tr.with_drift], "made_money")))
    P(pair("Trend long, stock indices, made money", "idx_long", cnt(idx[idx.side == 1], "made_money")))
    P(pair("Trend short, stock indices, made money", "idx_short", cnt(idx[idx.side == -1], "made_money")))
    P(pair("All variants beating random p95, avg trade", "beat_avg_all", cnt(res, "beat_avg")))
    P(pair("All variants beating random p95, per bar held", "beat_ppb_all", cnt(res, "beat_ppb")))
    P(pair("Trend long stock idx beat random (per bar)", "idx_long_beat_ppb", cnt(idx[idx.side == 1], "beat_ppb")))
    P(pair("Trend short stock idx beat random (per bar)", "idx_short_beat_ppb", cnt(idx[idx.side == -1], "beat_ppb")))
    w = oth[oth.with_drift]; a = oth[~oth.with_drift]
    P(pair("Trend other-8 with drift, made money", "oth_with_made", cnt(w, "made_money")))
    P(pair("Trend other-8 with drift, beat random (per bar)", "oth_with_beat_ppb", cnt(w, "beat_ppb")))
    P(pair("Trend other-8 against drift, made money", "oth_against_made", cnt(a, "made_money")))
    P(pair("Trend other-8 against drift, beat random (per bar)", "oth_against_beat_ppb", cnt(a, "beat_ppb")))
    P(pair("Fade long stock idx, made money", "fade_idx_long_made", cnt(fidx[fidx.side == 1], "made_money")))
    P(pair("Fade long stock idx, beat random (per bar)", "fade_idx_long_beat_ppb", cnt(fidx[fidx.side == 1], "beat_ppb")))
    P(pair("Fade short stock idx, made money", "fade_idx_short_made", cnt(fidx[fidx.side == -1], "made_money")))
    P(pair("Fade short stock idx, beat random (per bar)", "fade_idx_short_beat_ppb", cnt(fidx[fidx.side == -1], "beat_ppb")))
    thin_clear = int((~res.thin).sum())
    P(f"| Variants with >= {MIN_TRADES} trades | {CLAIMS['thin_clear'][0]} / 900 | {thin_clear} / {len(res)} |")
    P("")

    P("## Turtle 20/10 trend (entry 20, exit 10-bar channel), per market-side\n")
    t = res[(res.family == "trend") & (res.exit == "fast") & (res.N == 20)].copy()
    t["side"] = t.side.map({1: "long", -1: "short"})
    P("| Market | Side | With drift | Trades | Win % | Net $ | PF | Ret/DD | Beat rnd (avg) | Beat rnd (/bar) |")
    P("|---|---|---|---|---|---|---|---|---|---|")
    for _, r in t.iterrows():
        P(f"| {r.market} | {r.side} | {'y' if r.with_drift else 'n'} | {int(r.trades)} | "
          f"{r.win*100:.1f} | {r.net:,.0f} | {r.pf:.2f} | {r.retdd:.2f} | "
          f"{'y' if r.beat_avg else 'n'} | {'y' if r.beat_ppb else 'n'} |")
    wd = t[t.with_drift]
    P(f"\n20/10 with drift made money on {int(wd.made_money.sum())} of {len(wd)} markets "
      f"(page: 15 of 15); against drift on {int(t[~t.with_drift].made_money.sum())} of {len(t[~t.with_drift])} (page: 2 of 15). "
      f"Beat random per bar on {int(t.beat_ppb.sum())} of {len(t)} market-sides (page: 3 of 30).\n")

    P("## Exit comparison, trend with the drift (page: 73/73/72/65 of 75)\n")
    P("| Exit | Made money | Median PF | Median Ret/DD | Median trades | Median bars/trade |")
    P("|---|---|---|---|---|---|")
    ww = tr[tr.with_drift].copy()
    names = {"same": "Opposite line, same channel", "fast": "Opposite line, faster channel",
             "mid": "Middle line", "time20": "20 bars"}
    for k in ["same", "fast", "mid", "time20"]:
        g = ww[ww.exit == k]
        P(f"| {names[k]} | {int(g.made_money.sum())} of {len(g)} | {g.pf.replace(np.inf, np.nan).median():.2f} | "
          f"{g.retdd.replace(np.inf, np.nan).median():.2f} | {g.trades.median():.0f} | {g.bpt.median():.1f} |")
    P("")

    P("## Channel length, trend with the drift\n")
    P("| N | Made money | Median PF | Median trades |")
    P("|---|---|---|---|")
    for N in LENGTHS:
        g = ww[ww.N == N]
        P(f"| {N} | {int(g.made_money.sum())} of {len(g)} | "
          f"{g.pf.replace(np.inf, np.nan).median():.2f} | {g.trades.median():.0f} |")
    P("\n(page: N=200 median PF 3.09 on median 13 trades; N=20 made money 60 of 60, median 104 trades)\n")

    with open(out_md, "w") as fh:
        fh.write("\n".join(L))
    print("\n".join(L))


# ----------------------------------------------------------------- main ----
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir")
    ap.add_argument("--out-dir", default="donchian_out")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--synthetic", action="store_true",
                    help="run on synthetic random-walk data (plumbing check only)")
    args = ap.parse_args()

    if args.selftest:
        selftest()
        args.synthetic = True
    if not args.synthetic and not args.data_dir:
        ap.error("give --data-dir (or --selftest / --synthetic)")

    os.makedirs(args.out_dir, exist_ok=True)
    markets = []
    if args.synthetic:
        print("*** SYNTHETIC DATA: numbers below test the plumbing only, not the strategy ***\n")
        falling = {"6E", "6J", "NG", "ZW"}
        for i, s in enumerate(ALL_MARKETS):
            markets.append(Market(s, synthetic_market(100 + i, -0.03 if s in falling else 0.07)))
    else:
        for s in ALL_MARKETS:
            p = os.path.join(args.data_dir, f"{s}.csv")
            if not os.path.exists(p):
                print(f"[skip] {s}: {p} not found")
                continue
            markets.append(Market(s, load_csv(p)))
    if not markets:
        sys.exit("no markets loaded")

    rows = []
    for mi, m in enumerate(markets):
        print(f"running {m.sym} ({m.n} bars)...", flush=True)
        rows += run_market(m, mi)
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(args.out_dir, "results.csv"), index=False)
    report(res, os.path.join(args.out_dir, "report.md"))
    print(f"\nWrote {args.out_dir}/results.csv and report.md")


if __name__ == "__main__":
    main()
