"""Days on which no truck reaches the Pooler, over the 30 baseline diagnosis runs.

A day counts as "no truck" when the flow RDC -> POOL summed over the four crate
types is zero (columns 'Flow|RDC|POOL|TYPE_k' of daily_records.csv).
Day 0 is excluded (365 observed days per run, as in the KPI definitions).

Usage:  python analysis_no_truck_days.py datos output
Output: output/g6_days_without_truck.png and output/table_no_truck_days.csv
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

data_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "datos")
out_dir = Path(sys.argv[2] if len(sys.argv) > 2 else "output")
out_dir.mkdir(exist_ok=True)
SEEDS = range(101, 131)
BLUE, GREY, INK = "#257de0", "#e6e8ec", "#2b2f36"

inbound = {}
for s in SEEDS:
    d = pd.read_csv(data_dir / f"seed_{s}" / "run" / "daily_records.csv")
    d = d[d["Step"] >= 1]
    cols = [c for c in d.columns if c.startswith("Flow|RDC|POOL|")]
    inbound[s] = d[cols].sum(axis=1).to_numpy() / 200  # RTIs -> unit loads (1 UL = 200 RTI)

M = np.array([inbound[s] for s in SEEDS])          # runs x days (UL arriving)
zero = (M == 0)
per_run = zero.sum(axis=1)

pd.DataFrame({"seed": list(SEEDS), "days_without_truck": per_run,
              "share_of_days_%": per_run / M.shape[1] * 100}
             ).to_csv(out_dir / "table_no_truck_days.csv", index=False)

fig, (ax, bx) = plt.subplots(
    1, 2, figsize=(13, 6.4), gridspec_kw={"width_ratios": [3.2, 1], "wspace": 0.08}, sharey=True)

ax.imshow(np.where(zero, 1, 0), aspect="auto", cmap=matplotlib.colors.ListedColormap([GREY, BLUE]),
          interpolation="nearest", extent=[0.5, M.shape[1] + 0.5, len(SEEDS) - 0.5, -0.5])
ax.set_yticks(range(0, len(SEEDS), 2)); ax.set_yticklabels([str(s) for s in list(SEEDS)[::2]])
ax.set_xlabel("Day of the year"); ax.set_ylabel("Simulation run (seed)")
ax.set_title("Days with no truck at the Pooler (blue), 30 baseline runs", loc="left", color=INK)
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)

bx.barh(range(len(SEEDS)), per_run, color=BLUE, height=0.7)
mean = per_run.mean()
bx.axvline(mean, color=INK, lw=1.2, ls="--")
bx.text(mean + 0.6, -0.9, f"mean {mean:.1f} days\n({mean / M.shape[1] * 100:.1f}% of days)",
        fontsize=9, color=INK, va="bottom")
bx.set_xlabel("Days without truck per year"); bx.set_xlim(0, per_run.max() + 6)
bx.set_title(f"Range {per_run.min()}–{per_run.max()}", loc="left", color=INK, fontsize=10)
for sp in ("top", "right"):
    bx.spines[sp].set_visible(False)
bx.tick_params(axis="y", length=0)

fig.savefig(out_dir / "g6_days_without_truck.png", dpi=160, bbox_inches="tight", facecolor="white")
print(f"mean {mean:.2f}, min {per_run.min()}, max {per_run.max()}, share {mean / M.shape[1] * 100:.2f}%")
