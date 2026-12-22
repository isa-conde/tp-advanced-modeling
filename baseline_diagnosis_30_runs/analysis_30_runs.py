"""Baseline diagnosis over 30 simulated years (seeds 101-130).

Usage:
    python analysis_30_runs.py RUNS_FOLDER OUTPUT_FOLDER

RUNS_FOLDER must contain subfolders seed_101 ... seed_130, each with one run of
run_kpis.py (a subfolder holding daily_records.csv and kpis.json).

Output: CSV tables and PNG charts (all labels in English).
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

TYPES = ["TYPE_1", "TYPE_2", "TYPE_3", "TYPE_4"]
COLORS = {"TYPE_1": "#257de0", "TYPE_2": "#f47230", "TYPE_3": "#00b894", "TYPE_4": "#6a4ce2"}
KPI_NAMES = {
    "Average Backorders - POOL to Producers [RTI]": "Backorders POOL->PRO [RTI]",
    "Average Backorders - Producers to RDC [RTI]": "Backorders PRO->RDC [RTI]",
    "Zero-Stock Frequency [%]": "Zero-stock frequency [%]",
    "RTI Turnover [completed cycles / initial RTI]": "Turnover [cycles/RTI]",
    "Average Cycle Time [days / completed cycle]": "Cycle time [days]",
}
INK, GREY = "#191919", "#666666"
BO = "Backorders POOL->PRO [RTI]"


def thousands(n):
    return format(int(round(n)), ",")


def find_run(seed_dir):
    runs = sorted(p.parent for p in seed_dir.glob("*/daily_records.csv"))
    if not runs:
        raise FileNotFoundError(seed_dir)
    return runs[-1]


def load(root):
    rows, daily = [], {}
    for seed_dir in sorted(root.glob("seed_*"), key=lambda p: int(p.name.split("_")[1])):
        seed = int(seed_dir.name.split("_")[1])
        run = find_run(seed_dir)
        kp = json.loads((run / "kpis.json").read_text())["kpis"]
        d = pd.read_csv(run / "daily_records.csv").iloc[1:]  # drop day 0
        daily[seed] = d.reset_index(drop=True)
        row = {"seed": seed}
        for k, name in KPI_NAMES.items():
            row[name] = kp[k]
        for t in TYPES:
            wash = d[f"Stock|POOL_WASHED|{t}"]
            bo = d[f"Backorders|POOL_WASHED|{t}"]
            row[f"days_zero_washed_stock_{t}"] = int((wash <= 0).sum())
            row[f"days_washed_backorder_{t}"] = int((bo > 0).sum())
            row[f"mean_washed_backorder_{t}"] = float(bo.mean())
        rows.append(row)
    return pd.DataFrame(rows).set_index("seed"), daily


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#cccccc")
    ax.tick_params(colors=GREY, labelsize=9)
    ax.grid(axis="y", color="#eeeeee", linewidth=0.8)
    ax.set_axisbelow(True)


def fig_variability(df, out):
    s = df[BO].sort_values()
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.vlines(range(len(s)), 0, s.values, color="#257de0", linewidth=2)
    ax.plot(range(len(s)), s.values, "o", color="#257de0", markersize=6,
            markeredgecolor="white", markeredgewidth=1.5)
    ax.set_xticks(range(len(s)))
    ax.set_xticklabels(s.index, rotation=90, fontsize=7)
    ax.set_xlabel("Run (each one is a simulated year), sorted from lowest to highest", color=GREY)
    ax.set_ylabel("Average backorders POOL to producers [RTI]", color=GREY)
    zero = int((s <= 0.5).sum())
    ax.set_title(f"Same system, {len(s)} different years: {zero} with no backorders, "
                 f"the worst with {thousands(s.max())} RTI", loc="left", color=INK, fontsize=11)
    style(ax)
    fig.tight_layout()
    fig.savefig(out, dpi=170)
    plt.close(fig)


def fig_heatmap(df, out):
    m = df[[f"days_washed_backorder_{t}" for t in TYPES]].copy()
    m.columns = TYPES
    m = m.loc[df[BO].sort_values().index]
    fig, ax = plt.subplots(figsize=(6.2, 8))
    im = ax.imshow(m.values, aspect="auto", cmap="Blues", vmin=0)
    ax.set_xticks(range(4))
    ax.set_xticklabels(TYPES, fontsize=9)
    ax.set_yticks(range(len(m)))
    ax.set_yticklabels(m.index, fontsize=7)
    ax.set_ylabel("Run (sorted by total backorders)", color=GREY)
    ax.set_title("Days with overdue washed-crate orders, by crate type\n(the failing type changes from year to year)",
                 loc="left", color=INK, fontsize=11)
    for i in range(m.shape[0]):
        for j in range(4):
            v = m.values[i, j]
            if v > 0:
                ax.text(j, i, int(v), ha="center", va="center", fontsize=6,
                        color="white" if v > m.values.max() * 0.55 else INK)
    cb = fig.colorbar(im, ax=ax, fraction=0.04)
    cb.set_label("days out of 365", color=GREY)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.tight_layout()
    fig.savefig(out, dpi=170)
    plt.close(fig)


def fig_typical_vs_bad(df, daily, out):
    s = df[BO].sort_values()
    bad, med = s.index[-1], s.index[len(s) // 2]
    t_bad = max(TYPES, key=lambda t: df.loc[bad, f"mean_washed_backorder_{t}"])
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=False)
    for ax, seed, label in zip(axes, (med, bad), ("Typical year (median)", "Worst year")):
        d = daily[seed]
        x = np.arange(1, len(d) + 1)
        ax.plot(x, d[f"Stock|POOL_WASHED|{t_bad}"], color="#257de0", linewidth=2, label="Washed")
        ax.plot(x, d[f"Stock|POOL_UNWASHED|{t_bad}"], color="#f47230", linewidth=2, label="Unwashed")
        bo = d[f"Backorders|POOL_WASHED|{t_bad}"]
        ax.set_title(f"{label}: run {seed}", loc="left", color=INK, fontsize=10)
        ax.set_xlabel("Day (red ticks: days with overdue washed orders)", color=GREY, fontsize=9)
        style(ax)
        ax.legend(frameon=False, fontsize=8, loc="upper left")
        days = x[bo.values > 0]
        ymax = ax.get_ylim()[1]
        ax.set_ylim(-0.07 * ymax, ymax)
        if len(days):
            ax.plot(days, np.full(len(days), -0.035 * ymax), "|", color="#c0392b", markersize=7)
    axes[0].set_ylabel(f"Pooler stock, {t_bad} [RTI]", color=GREY)
    fig.suptitle(f"Mechanism: washed stock runs out while unwashed stock piles up ({t_bad})",
                 x=0.01, ha="left", color=INK, fontsize=11)
    fig.tight_layout()
    fig.savefig(out, dpi=170)
    plt.close(fig)
    return med, bad, t_bad


def fig_spaghetti(daily, out):
    fig, axes = plt.subplots(2, 2, figsize=(11, 7), sharex=True, sharey=True)
    for ax, t in zip(axes.ravel(), TYPES):
        mat = np.array([d[f"Stock|POOL_WASHED|{t}"].values for d in daily.values()])
        x = np.arange(1, mat.shape[1] + 1)
        for row in mat:
            ax.plot(x, row, color="#257de0", alpha=0.25, linewidth=0.9)
        ax.plot(x, np.median(mat, axis=0), color=INK, linewidth=2, label="median across years")
        ax.axhline(0, color="#c0392b", linewidth=1)
        ax.set_title(t, loc="left", color=INK, fontsize=10)
        style(ax)
    axes[0, 0].legend(frameon=False, fontsize=8, loc="upper left")
    for ax in axes[1]:
        ax.set_xlabel("Day", color=GREY)
    for ax in axes[:, 0]:
        ax.set_ylabel("Washed stock at the Pooler [RTI]", color=GREY, fontsize=9)
    fig.suptitle(f"Washed stock day by day: each line is one simulated year ({len(daily)} years)",
                 x=0.01, ha="left", color=INK, fontsize=11)
    fig.tight_layout()
    fig.savefig(out, dpi=170)
    plt.close(fig)


def fig_prob_zero(daily, out):
    fig, ax = plt.subplots(figsize=(9, 4.2))
    n = len(daily)
    ends = {}
    for t in TYPES:
        mat = np.array([(d[f"Stock|POOL_WASHED|{t}"].values <= 0) for d in daily.values()])
        share = pd.Series(100 * mat.mean(axis=0)).rolling(7, min_periods=1).mean().values
        ax.plot(np.arange(1, len(share) + 1), share, color=COLORS[t], linewidth=2)
        ends[t] = share[-1]
    ys, last = {}, -99
    for t in sorted(TYPES, key=lambda k: ends[k]):
        y = max(ends[t], last + 1.4)
        ys[t], last = y, y
    for t in TYPES:
        ax.text(369, ys[t], t, color=COLORS[t], fontsize=9, va="center")
    ax.set_xlim(0, 365 + 40)
    ax.set_xlabel("Day", color=GREY)
    ax.set_ylabel(f"% of the {n} years with no washed stock (7-day moving avg.)", color=GREY, fontsize=9)
    ax.set_title("After the first month, on any day some years have no washed crates of some type",
                 loc="left", color=INK, fontsize=11)
    style(ax)
    fig.tight_layout()
    fig.savefig(out, dpi=170)
    plt.close(fig)


def main():
    root, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    df, daily = load(root)
    df.to_csv(out / "table_per_run.csv")
    kcols = list(KPI_NAMES.values())
    summ = df[kcols].agg(["mean", "std", "min", "median", "max"]).T
    summ["cv_%"] = 100 * summ["std"] / summ["mean"]
    summ["runs_with_zero_value"] = [(df[c] <= 1e-9).sum() for c in kcols]
    summ.to_csv(out / "table_kpi_summary.csv")
    fig_variability(df, out / "g1_variability_across_runs.png")
    fig_heatmap(df, out / "g2_failing_type_by_run.png")
    med, bad, t_bad = fig_typical_vs_bad(df, daily, out / "g3_typical_vs_worst_year.png")
    fig_spaghetti(daily, out / "g4_daily_washed_stock_30_years.png")
    fig_prob_zero(daily, out / "g5_share_of_years_without_washed_stock.png")
    per_type = pd.DataFrame({
        "mean_days_with_washed_backorder": [df[f"days_washed_backorder_{t}"].mean() for t in TYPES],
        "runs_with_any_overdue_day": [(df[f"days_washed_backorder_{t}"] > 0).sum() for t in TYPES],
        "mean_washed_backorder_RTI": [df[f"mean_washed_backorder_{t}"].mean() for t in TYPES],
    }, index=TYPES)
    per_type.to_csv(out / "table_per_type.csv")
    print(summ.round(3).to_string())
    print(per_type.round(2).to_string())
    print("median run:", med, "worst run:", bad, "worst type:", t_bad)


if __name__ == "__main__":
    main()
