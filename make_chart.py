"""Builds assets/summary.png from results/results_4etf.csv"""
import pandas as pd, numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

r = pd.read_csv("results/results_4etf.csv")
BLUE, RED, GREY, GREEN = "#2f6fdb", "#d9534f", "#8a8f98", "#2e9e6b"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "axes.titlesize": 11})
fig, ax = plt.subplots(2, 2, figsize=(13, 9))
fig.suptitle("Donchian channel replication: 240 variants on 4 ETFs (SPY, QQQ, IWM, DIA)\n"
             "Trend profits come from the market's drift, not from the entry signal",
             fontsize=13, fontweight="bold")

groups = [("trend", True, "Trend\nwith drift"), ("trend", False, "Trend\nagainst drift"),
          ("fade", True, "Fade\nwith drift"), ("fade", False, "Fade\nagainst drift")]
lab, made, bavg, bppb, ns = [], [], [], [], []
for fam, wd, name in groups:
    g = r[(r.family == fam) & (r.with_drift == wd)]
    lab.append(name); ns.append(len(g))
    made.append(g.made_money.mean() * 100); bavg.append(g.beat_avg.mean() * 100); bppb.append(g.beat_ppb.mean() * 100)

a = ax[0, 0]
bars = a.bar(lab, made, color=[BLUE, RED, BLUE, RED])
for b, v, n in zip(bars, made, ns):
    a.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.0f}%\n(n={n})", ha="center", fontsize=9)
a.set_ylim(0, 118); a.set_ylabel("% of variants that made money")
a.set_title("A. Profit depends on trading with the drift")

a = ax[0, 1]
x = np.arange(4); w = 0.38
a.bar(x - w / 2, bavg, w, label="Beat random: avg trade", color=GREY)
a.bar(x + w / 2, bppb, w, label="Beat random: profit per bar held", color=GREEN)
for xi, v in zip(x - w / 2, bavg): a.text(xi, v + 1, f"{v:.0f}%", ha="center", fontsize=9)
for xi, v in zip(x + w / 2, bppb): a.text(xi, v + 1, f"{v:.0f}%", ha="center", fontsize=9)
a.set_xticks(x); a.set_xticklabels(lab); a.set_ylim(0, 75)
a.set_ylabel("% of variants above random 95th pct"); a.legend(frameon=False, fontsize=9)
a.set_title("B. Beating random entries (100 runs each)")

q = r[(r.market == "QQQ") & (r.family == "trend") & (r.side == 1)]
names = {"same": "Same-channel exit", "fast": "Faster-channel exit", "mid": "Middle-line exit", "time20": "20-bar exit"}
cols = {"same": BLUE, "fast": GREEN, "mid": "#e0a030", "time20": RED}
Ns = sorted(q.N.unique())
a = ax[1, 0]
for k in ["same", "fast", "mid", "time20"]:
    s = q[q.exit == k].sort_values("N")
    a.plot(range(len(Ns)), s.net / 1000, marker="o", color=cols[k], label=names[k])
a.set_xticks(range(len(Ns))); a.set_xticklabels(Ns); a.set_xlabel("Entry channel length N")
a.set_ylabel("Net profit ($ thousands)")
bh = q.buyhold.iloc[0]
a.set_title("C. QQQ trend-long net profit"); a.set_ylim(10, 105)
a.text(0.98, 0.04, f"QQQ buy & hold, same sizing: ${bh/1000:,.0f}k\n(0 of 20 variants beat random per bar held)",
       transform=a.transAxes, ha="right", fontsize=9, color="#333",
       bbox=dict(boxstyle="round", fc="#f3f4f6", ec="#d0d3d8"))
a.legend(frameon=False, fontsize=9, loc="upper left")

a = ax[1, 1]
for k in ["same", "fast", "mid", "time20"]:
    s = q[q.exit == k].sort_values("N")
    a.plot(range(len(Ns)), s.trades, marker="o", color=cols[k], label=names[k])
a.axhline(50, color="#444", ls="--", lw=1); a.text(len(Ns) - 1, 56, "50-trade minimum", ha="right", fontsize=9)
a.set_yscale("log"); a.set_xticks(range(len(Ns))); a.set_xticklabels(Ns)
a.set_xlabel("Entry channel length N"); a.set_ylabel("Trades (log scale)")
a.set_title("D. Long channels give very few trades (QQQ)")

fig.text(0.5, 0.005, "Frictionless, $35k whole shares, one position at a time. Partial replication: IWM and DIA have only ~2 years of data. Not financial advice.",
         ha="center", fontsize=8.5, color="#555")
plt.tight_layout(rect=[0, 0.02, 1, 0.94])
plt.savefig("assets/summary.png", dpi=160, facecolor="white")
