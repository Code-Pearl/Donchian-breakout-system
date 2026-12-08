# Donchian Channel Replication

An independent re-implementation and test of the claims in
[StatOasis: *Donchian Channel, How It Works, 900 Backtests, 15 Markets*](https://statoasis.com/overfit/research/donchian-channel).

The study asks a simple question: when a Donchian breakout system makes money, is that the **signal**, or just the **market's drift**? This repo rebuilds the 900-variant test from the page's published rules so the claims can be checked, not taken on trust.

![Summary](assets/summary.png)

## Status: partial replication

| | Study | This repo so far |
|---|---|---|
| Markets | 15 (7 stock indices, 8 other) | **4 ETFs**: SPY, QQQ, IWM, DIA |
| Variants | 900 | 240 |
| History | 2004 to 2026 | QQQ 2005+, SPY 2018+, IWM/DIA about 2 years |

Only **QQQ** has a history close to the study window. IWM and DIA have roughly 7 to 8 trades per variant, so treat them as a smoke test. **The page's exact counts (283/300, 111/900, ...) are not reproduced yet.** That needs all 15 markets (see [Contributing data](#contributing-data)).

## Summary of findings

On the data available, the study's central claim holds:

- **Drift decides profit.** Trend variants traded *with* the market's drift made money on 68 of 80 runs; *against* it, 2 of 80. Every QQQ trend short lost money.
- **The signal rarely beats chance.** Against 100 random-entry runs per variant, only 3 of 80 with-drift trend variants beat the 95th percentile on profit per bar held. On QQQ, 0 of 20 did.
- **Fades fare better than trends on stock indices.** Buying breakdowns of the lower channel made money on 32 of 40 with-drift variants and beat random per bar on 11 of 40 (28%).
- **Long channels are statistically thin.** QQQ's 200-bar variants made 5 to 13 trades; 48 of 240 variants cleared 50 trades.
- **Buy and hold is far larger.** QQQ trend-long variants earned $32k to $99k; buy and hold on the same sizing earned about $694k.

| Group (4 ETFs) | Variants | Made money | Beat random: avg trade | Beat random: per bar held |
|---|---|---|---|---|
| Trend, with drift | 80 | 68 | 23 | 3 |
| Trend, against drift | 80 | 2 | 1 | 2 |
| Fade, with drift | 40 | 32 | 25 | 11 |
| Fade, against drift | 40 | 10 | 8 | 7 |

Full output: [`results/report_4etf.md`](results/report_4etf.md), per-variant data: [`results/results_4etf.csv`](results/results_4etf.csv).

## What is tested

- **Channel**: highest high / lowest low of N bars (N = 10, 20, 55, 100, 200). Signals compare the close with the *prior* bar's line; fills at the next open.
- **Trend**: long on close above the upper line, short on close below the lower line. Exits: opposite line of the same channel, of a faster channel (10/5, 20/10, 55/20, 100/50, 200/100), the middle line, or 20 bars.
- **Fade**: the opposite entries. Exits: back across the middle line, or 5 bars.
- **Sizing**: $35,000 in whole shares (ETFs) or one contract (futures). One position at a time, no stops, no costs.
- **Window**: entries 2004-01-02 to 2026-08-20.
- **Random control**: 100 seeded random-entry runs per variant (seed 20260803), with the same side, exit and signal count. A variant "beats random" above the 95th percentile.
- **With drift**: long if the market's buy and hold made money over the window, else short (hindsight, as in the study).

## Verification

`python donchian_replication.py --selftest` runs:

1. the fast engine against an independent bar-by-bar engine on all 60 rule/length/side combinations (0 mismatches),
2. a causality check (truncating future data leaves earlier trades unchanged),
3. a hand-checkable example.

## Usage

```bash
pip install numpy pandas matplotlib
python donchian_replication.py --selftest                 # verify the engine
python donchian_replication.py --data-dir ./data          # run on your CSVs
python make_chart.py                                      # rebuild assets/summary.png
```

Put one CSV per market in `data/` named `SPY.csv`, `QQQ.csv`, `IWM.csv`, `DIA.csv`, `ES.csv`, `NQ.csv`, `YM.csv`, `GC.csv`, `NG.csv`, `RB.csv`, `ZN.csv`, `ZW.csv`, `SB.csv`, `6E.csv`, `6J.csv`, with `date/time, open, high, low, close` columns. Missing markets are skipped. Check futures point values in `POINT_VALUE` against your data's quoting.

## Assumptions and limits

The page does not specify everything, so these are my choices:

- Random-run signal count = the variant's raw signal count (before the one-position filter).
- Exits may trigger on the fill bar's own close; time exits fill K bars after the entry fill.
- Ret/DD = net profit / max closed-trade drawdown.
- Costs are not modelled (the page's cost schedule is unspecified).
- QQQ data appears dividend-adjusted, which slightly alters whole-share sizing.
- Data vendor and futures roll method will move results; expect counts to differ from the page by tens, not to match exactly.

## Contributing data

The most useful contribution is clean OHLC data for the missing markets (ES, NQ, YM, GC, NG, RB, ZN, ZW, SB, 6E, 6J) and full-length SPY, IWM and DIA back to 2004. Data files are not included in this repo.

## Disclaimer

Research code for studying backtest methodology. Not financial advice. Past results do not predict future returns.

## Credit

Rules and claims are from the StatOasis page linked above. This repo is an independent implementation and is not affiliated with StatOasis.
