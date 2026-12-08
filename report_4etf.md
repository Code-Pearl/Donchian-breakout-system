# Donchian replication: 240 variants on 4 markets

Window 2004-01-02 .. 2026-08-20. Frictionless. Random control: 100 runs/variant, seed 20260803.

## Headline claims: page vs this run

| Claim | Page | This run |
|---|---|---|
| Trend with drift made money | 283 / 300 | 68 / 80 |
| Trend against drift made money | 43 / 300 | 2 / 80 |
| Trend long, stock indices, made money | 131 / 140 | 68 / 80 |
| Trend short, stock indices, made money | 0 / 140 | 2 / 80 |
| All variants beating random p95, avg trade | 260 / 900 | 57 / 240 |
| All variants beating random p95, per bar held | 111 / 900 | 23 / 240 |
| Trend long stock idx beat random (per bar) | 3 / 140 | 3 / 80 |
| Trend short stock idx beat random (per bar) | 0 / 140 | 2 / 80 |
| Trend other-8 with drift, made money | 152 / 160 | 0 / 0 |
| Trend other-8 with drift, beat random (per bar) | 40 / 160 | 0 / 0 |
| Trend other-8 against drift, made money | 43 / 160 | 0 / 0 |
| Trend other-8 against drift, beat random (per bar) | 21 / 160 | 0 / 0 |
| Fade long stock idx, made money | 67 / 70 | 32 / 40 |
| Fade long stock idx, beat random (per bar) | 15 / 70 | 11 / 40 |
| Fade short stock idx, made money | 8 / 70 | 10 / 40 |
| Fade short stock idx, beat random (per bar) | 16 / 70 | 7 / 40 |
| Variants with >= 50 trades | 495 / 900 | 48 / 240 |

## Turtle 20/10 trend (entry 20, exit 10-bar channel), per market-side

| Market | Side | With drift | Trades | Win % | Net $ | PF | Ret/DD | Beat rnd (avg) | Beat rnd (/bar) |
|---|---|---|---|---|---|---|---|---|---|
| SPY | long | y | 40 | 55.0 | 25,834 | 3.80 | 12.89 | y | n |
| SPY | short | n | 32 | 18.8 | -20,118 | 0.29 | -1.00 | n | n |
| QQQ | long | y | 96 | 52.1 | 59,799 | 2.28 | 9.20 | n | n |
| QQQ | short | n | 79 | 19.0 | -54,347 | 0.35 | -0.89 | n | n |
| IWM | long | y | 8 | 62.5 | 5,408 | 3.56 | 2.98 | y | y |
| IWM | short | n | 7 | 14.3 | -11,327 | 0.12 | -1.00 | n | n |
| DIA | long | y | 8 | 62.5 | 2,591 | 2.39 | 2.68 | n | n |
| DIA | short | n | 7 | 14.3 | -5,441 | 0.11 | -1.00 | n | n |

20/10 with drift made money on 4 of 4 markets (page: 15 of 15); against drift on 0 of 4 (page: 2 of 15). Beat random per bar on 1 of 8 market-sides (page: 3 of 30).

## Exit comparison, trend with the drift (page: 73/73/72/65 of 75)

| Exit | Made money | Median PF | Median Ret/DD | Median trades | Median bars/trade |
|---|---|---|---|---|---|
| Opposite line, same channel | 17 of 20 | 3.34 | 5.81 | 6 | 113.8 |
| Opposite line, faster channel | 16 of 20 | 2.33 | 2.84 | 10 | 50.2 |
| Middle line | 18 of 20 | 2.86 | 4.46 | 12 | 67.6 |
| 20 bars | 17 of 20 | 1.79 | 1.98 | 24 | 20.0 |

## Channel length, trend with the drift

| N | Made money | Median PF | Median trades |
|---|---|---|---|
| 10 | 12 of 16 | 1.46 | 32 |
| 20 | 16 of 16 | 2.65 | 19 |
| 55 | 15 of 16 | 2.54 | 10 |
| 100 | 15 of 16 | 3.47 | 8 |
| 200 | 10 of 16 | 2.43 | 5 |

(page: N=200 median PF 3.09 on median 13 trades; N=20 made money 60 of 60, median 104 trades)
