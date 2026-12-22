"""Task 3 ANOVA (Advanced Modeling for Operations) with GPU permutation/bootstrap inference.

Run from AM_REN/anova_task3 inside the anova_env virtual environment:
    python anova_task3_gpu.py
"""
import os

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
os.environ.setdefault("PYTHONUTF8", "1")

import datetime as dt
import hashlib
import shutil
import stat
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
import scipy.stats as st
import statsmodels
import statsmodels.formula.api as smf
import torch
from statsmodels.stats.anova import anova_lm
from statsmodels.stats.multitest import multipletests

# ----------------------------------------------------------------------------
# Paths and constants
# ----------------------------------------------------------------------------
HERE = Path(__file__).resolve().parent            # AM_REN/anova_task3
AM_REN = HERE.parent
INPUT_DIR = HERE / "input"
OUT = HERE / "output"
CSV_OUT = OUT / "csv"
EXTRACT_DIR = AM_REN / "anova_input"
RUN_LOG = HERE / "run_log.txt"
GPU_LOG = HERE / "gpu_log.txt"

SEED = 20261222
SCENARIOS = ["baseline", "g_global_selection"]
DEMANDS = [5000, 7000, 9000]
CAPACITIES = [15, 20, 25]
SEEDS = list(range(101, 121))
KPIS = ["pool_backorders", "zero_stock_pct", "cycle_days", "producer_backorders", "turnover"]
PRIMARY = KPIS[:3]
LOG_KPIS = {"pool_backorders", "producer_backorders", "zero_stock_pct"}
HIGHER_IS_BETTER = {"turnover"}
KPI_NAME = {
    "pool_backorders": "Pooler backorders",
    "zero_stock_pct": "Zero-stock frequency",
    "cycle_days": "Cycle time",
    "producer_backorders": "Producer backorders",
    "turnover": "Turnover",
}
KPI_UNIT = {
    "pool_backorders": "RTI",
    "zero_stock_pct": "%",
    "cycle_days": "days",
    "producer_backorders": "RTI",
    "turnover": "cycles per RTI",
}
Y_LABEL = {
    "pool_backorders": "log(1 + backorders [RTI])",
    "producer_backorders": "log(1 + backorders [RTI])",
    "zero_stock_pct": "log(1 + zero-stock frequency [%])",
    "cycle_days": "cycle time [days]",
    "turnover": "turnover [cycles per RTI]",
}
EXPECTED_POOL_MEANS = {
    (15, 5000): (21156.00, 0.00), (15, 7000): (90561.15, 28646.58), (15, 9000): (240746.03, 189222.25),
    (20, 5000): (95.04, 0.00), (20, 7000): (4483.56, 0.36), (20, 9000): (66692.88, 32447.97),
    (25, 5000): (0.00, 0.00), (25, 7000): (5.95, 0.00), (25, 9000): (3865.97, 0.58),
}
TERMS = ["C(scenario)", "C(demand)", "C(capacity)", "C(scenario):C(demand)", "C(scenario):C(capacity)",
         "C(demand):C(capacity)", "C(scenario):C(demand):C(capacity)", "C(seed)", "Residual"]
EXPECTED_DF = [1, 2, 2, 2, 2, 4, 4, 19, 323]
COL_BASE, COL_G = "#f47230", "#257de0"

N_EXACT = 2 ** 20
EXACT_BATCH = 131072
B_BOOT = 200_000
BOOT_BATCH = 50_000
N_GLOBAL = 1_000_000
GLOBAL_BATCH = 50_000
B_OMNI = 100_000
OMNI_BATCH = 5_000

plt.rcParams.update({"font.family": "DejaVu Sans", "savefig.facecolor": "white", "figure.facecolor": "white"})

CHECKS = []  # (check, expected, observed, result)


def log(msg: str) -> None:
    line = f"[{dt.datetime.now().isoformat(timespec='seconds')}] {msg}"
    print(line, flush=True)
    with RUN_LOG.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def gpu_log(msg: str) -> None:
    with GPU_LOG.open("a", encoding="utf-8") as fh:
        fh.write(msg + "\n")


def check(name, expected, observed, ok, abort=True):
    CHECKS.append({"check": name, "expected": str(expected), "observed": str(observed),
                   "result": "PASS" if ok else "FAIL"})
    log(f"CHECK {name}: {'PASS' if ok else 'FAIL'} (expected={expected}; observed={observed})")
    if not ok and abort:
        write_checks()
        raise SystemExit(f"Check failed: {name}; expected={expected}; observed={observed}")


def write_checks():
    pd.DataFrame(CHECKS).to_csv(CSV_OUT / "checks.csv", index=False, encoding="utf-8")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ----------------------------------------------------------------------------
# 1. Input
# ----------------------------------------------------------------------------
def locate_input() -> Path:
    zips = sorted(AM_REN.glob("*tp-advanced-modeling_repo*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
    if zips:
        z = zips[0]
        log(f"Input zip: {z.name} (sha256={sha256(z)})")
        if EXTRACT_DIR.exists():
            def _onexc(func, path, _exc):
                os.chmod(path, stat.S_IWRITE)
                time.sleep(0.2)
                func(path)
            shutil.rmtree(EXTRACT_DIR, onexc=_onexc)

        with zipfile.ZipFile(z) as zf:
            members = [n for n in zf.namelist() if n.endswith("task3_all_runs.csv")]
            for n in members:
                zf.extract(n, EXTRACT_DIR)
        cands = [p for p in EXTRACT_DIR.rglob("task3_all_runs.csv") if "task3_factorial_g_dirty_only" in p.parts]
    else:
        cands = []
        for sub in ["repo", "tp-advanced-modeling"]:
            d = AM_REN / sub
            if d.exists():
                cands += [p for p in d.rglob("task3_all_runs.csv") if "task3_factorial_g_dirty_only" in p.parts]
    if len(cands) != 1:
        raise SystemExit(f"Expected exactly one task3_factorial_g_dirty_only/task3_all_runs.csv, found {len(cands)}: {cands}")
    src = cands[0]
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    dst = INPUT_DIR / "task3_all_runs.csv"
    shutil.copy2(src, dst)
    log(f"Source CSV: {src.relative_to(AM_REN)}")
    log(f"Copied to: {dst.relative_to(AM_REN)}; SHA-256 = {sha256(dst)}")
    return dst


def validate(df: pd.DataFrame) -> None:
    check("rows == 360", 360, len(df), len(df) == 360)
    dup = int(df.duplicated(["scenario", "capacity", "demand", "seed"]).sum())
    check("no duplicate (scenario, capacity, demand, seed)", 0, dup, dup == 0)
    bad = []
    for s in SCENARIOS:
        for c in CAPACITIES:
            for d in DEMANDS:
                sub = df[(df.scenario == s) & (df.capacity == c) & (df.demand == d)]
                if len(sub) != 20 or sorted(sub.seed.tolist()) != SEEDS:
                    bad.append((s, c, d, len(sub)))
    check("each (scenario, capacity, demand) has 20 rows and seeds 101-120", "0 bad cells", f"{len(bad)} bad cells {bad}", not bad)
    na = int(df[KPIS + ["scenario", "capacity", "demand", "seed"]].isna().sum().sum())
    check("no missing values in KPIs and factors", 0, na, na == 0)
    inv = df.inventory_conserved.astype(str).str.lower().eq("true")
    check("inventory_conserved True in all rows", 360, int(inv.sum()), bool(inv.all()))
    w = df.pivot_table(index=["capacity", "demand", "seed"], columns="scenario", values="demand_plan_sha256", aggfunc="first")
    mism = int((w["baseline"] != w["g_global_selection"]).sum())
    check("demand_plan_sha256 identical between scenarios within (capacity, demand, seed)", 0, mism, mism == 0)
    m = df.groupby(["capacity", "demand", "scenario"]).pool_backorders.mean()
    worst, bad = 0.0, []
    for (c, d), (eb, eg) in EXPECTED_POOL_MEANS.items():
        for s, e in zip(SCENARIOS, (eb, eg)):
            diff = abs(m[(c, d, s)] - e)
            worst = max(worst, diff)
            if diff > 0.5:
                bad.append((c, d, s, e, round(m[(c, d, s)], 2)))
    check("pool_backorders cell means match reference (abs tol 0.5)", "all |diff| <= 0.5",
          f"max |diff| = {worst:.4f}; mismatches = {bad}", not bad)


# ----------------------------------------------------------------------------
# 2. Part A: parametric ANOVA (CPU)
# ----------------------------------------------------------------------------
def tci(x):
    x = np.asarray(x, float)
    n = len(x)
    mean, sd = x.mean(), x.std(ddof=1)
    h = st.t.ppf(0.975, n - 1) * sd / np.sqrt(n) if sd > 0 else 0.0
    return mean, sd, mean - h, mean + h


def part_a(df):
    anova_tabs, assumptions, resid_store, cell_rows = {}, [], {}, []
    for k in KPIS:
        y = f"y_{k}"
        model = smf.ols(f"{y} ~ C(scenario) * C(demand) * C(capacity) + C(seed)", data=df).fit()
        tab = anova_lm(model, typ=2)
        tab = tab.reindex(TERMS)
        tab["mean_sq"] = tab["sum_sq"] / tab["df"]
        ss_res = tab.loc["Residual", "sum_sq"]
        tab["partial_eta_sq"] = tab["sum_sq"] / (tab["sum_sq"] + ss_res)
        tab.loc["Residual", "partial_eta_sq"] = np.nan
        tab = tab.reset_index().rename(columns={"index": "term"})[["term", "sum_sq", "df", "mean_sq", "F", "PR(>F)", "partial_eta_sq"]]
        check(f"[{k}] Part A df_resid == 323", 323, model.df_resid, int(round(model.df_resid)) == 323)
        dfs = [int(round(v)) for v in tab["df"]]
        check(f"[{k}] Part A term df == {EXPECTED_DF}", EXPECTED_DF, dfs, dfs == EXPECTED_DF)
        anova_tabs[k] = tab
        r = model.resid.values
        sh = st.shapiro(r)
        groups = [r[((df.scenario == s) & (df.demand == d) & (df.capacity == c)).values]
                  for s in SCENARIOS for d in DEMANDS for c in CAPACITIES]
        lev = st.levene(*groups, center="median")
        zero_var = int(sum(df[(df.scenario == s) & (df.demand == d) & (df.capacity == c)][y].var(ddof=1) == 0
                           for s in SCENARIOS for d in DEMANDS for c in CAPACITIES))
        assumptions.append({"kpi": k, "shapiro_W": sh.statistic, "shapiro_p": sh.pvalue,
                            "levene_BF_stat": lev.statistic, "levene_BF_p": lev.pvalue,
                            "zero_variance_cells_of_18": zero_var,
                            "approximate": bool(sh.pvalue < 0.05 or lev.pvalue < 0.05)})
        resid_store[k] = (model.fittedvalues.values, r)
        log(f"Part A [{k}]: Shapiro p={sh.pvalue:.3g}, Levene p={lev.pvalue:.3g}, zero-variance cells={zero_var}")
    return anova_tabs, pd.DataFrame(assumptions), resid_store


def descriptives(df):
    rows = []
    for k in KPIS:
        for s in SCENARIOS:
            for c in CAPACITIES:
                for d in DEMANDS:
                    x = df[(df.scenario == s) & (df.capacity == c) & (df.demand == d)][k].values
                    mean, sd, lo, hi = tci(x)
                    rows.append({"kpi": k, "scenario": s, "capacity": c, "demand": d, "n": len(x), "mean": mean,
                                 "sd": sd, "median": np.median(x), "min": x.min(), "max": x.max(),
                                 "ci95_low": lo, "ci95_high": hi})
    return pd.DataFrame(rows)


def means_table(df):
    rows = []
    for k in KPIS:
        for scale, col in (("original", k), ("transformed", f"y_{k}")):
            for s in SCENARIOS:
                for c in CAPACITIES:
                    for d in DEMANDS:
                        x = df[(df.scenario == s) & (df.capacity == c) & (df.demand == d)][col].values
                        mean, sd, lo, hi = tci(x)
                        rows.append({"kpi": k, "scale": scale, "type": "cell", "scenario": s, "capacity": c,
                                     "demand": d, "n": len(x), "mean": mean, "ci95_low": lo, "ci95_high": hi})
            for fac in ["scenario", "capacity", "demand"]:
                for lev, g in df.groupby(fac, observed=True):
                    rows.append({"kpi": k, "scale": scale, "type": f"marginal_{fac}",
                                 "scenario": lev if fac == "scenario" else "all",
                                 "capacity": lev if fac == "capacity" else "all",
                                 "demand": lev if fac == "demand" else "all",
                                 "n": len(g), "mean": g[col].mean(), "ci95_low": np.nan, "ci95_high": np.nan})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------
# 3. GPU monitor
# ----------------------------------------------------------------------------
class GpuMonitor(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.samples, self._halt, self.t0 = [], threading.Event(), None

    def run(self):
        self.t0 = time.perf_counter()
        while not self._halt.is_set():
            try:
                out = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used",
                                      "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout
                u, m = [float(v) for v in out.strip().splitlines()[0].split(",")]
                self.samples.append((time.perf_counter() - self.t0, u, m))
            except Exception as exc:  # noqa: BLE001
                self.samples.append((time.perf_counter() - self.t0, np.nan, np.nan))
                log(f"nvidia-smi sample failed: {exc}")
            self._halt.wait(0.5)

    def stop(self):
        self._halt.set()
        self.join()


# ----------------------------------------------------------------------------
# 4. Part B: GPU inference
# ----------------------------------------------------------------------------
def tol_ge(stats_abs, T):
    return stats_abs >= abs(T) - 1e-9 * max(1.0, abs(T))


def exact_sign_counts_gpu(Dmat, device):
    """Dmat: (20, K) float64 on device. Returns int counts (K,) of |stats| >= |T|."""
    n, K = Dmat.shape
    T = Dmat.mean(dim=0)
    thr = T.abs() - 1e-9 * torch.clamp(T.abs(), min=1.0)
    counts = torch.zeros(K, dtype=torch.int64, device=device)
    shifts = torch.arange(n, device=device)
    for start in range(0, N_EXACT, EXACT_BATCH):
        idx = torch.arange(start, start + EXACT_BATCH, device=device)
        bits = (idx[:, None] >> shifts) & 1
        signs = 1.0 - 2.0 * bits.to(torch.float64)
        stats = (signs @ Dmat) / n
        counts += (stats.abs() >= thr[None, :]).sum(dim=0)
    return counts, T


def exact_sign_count_cpu(D):
    D = np.asarray(D, np.float64)
    n = len(D)
    T = D.mean()
    thr = abs(T) - 1e-9 * max(1.0, abs(T))
    cnt = 0
    shifts = np.arange(n, dtype=np.int64)
    for start in range(0, N_EXACT, 65536):
        idx = np.arange(start, start + 65536, dtype=np.int64)
        bits = (idx[:, None] >> shifts) & 1
        signs = 1.0 - 2.0 * bits.astype(np.float64)
        stats = (signs @ D) / n
        cnt += int((np.abs(stats) >= thr).sum())
    return cnt


def omni_F(Y):
    """Y: (..., n, a, b). Returns F_cap, F_dem, F_int, SS_err (each shape (...))."""
    n, a, b = Y.shape[-3:]
    m = Y.mean(dim=(-3, -2, -1))
    mc = Y.mean(dim=(-3, -1))
    md = Y.mean(dim=(-3, -2))
    mcd = Y.mean(dim=-3)
    ms = Y.mean(dim=(-2, -1))
    me = m[..., None]
    ss_cap = n * b * ((mc - me) ** 2).sum(-1)
    ss_dem = n * a * ((md - me) ** 2).sum(-1)
    ss_int = n * ((mcd - mc[..., :, None] - md[..., None, :] + m[..., None, None]) ** 2).sum(dim=(-2, -1))
    ss_seed = a * b * ((ms - me) ** 2).sum(-1)
    ss_tot = ((Y - m[..., None, None, None]) ** 2).sum(dim=(-3, -2, -1))
    ss_err = ss_tot - ss_seed - ss_cap - ss_dem - ss_int
    df_err = (n - 1) * (a * b - 1)
    mse = ss_err / df_err
    return (ss_cap / 2) / mse, (ss_dem / 2) / mse, (ss_int / 4) / mse, ss_err


def part_b(pairs, device, g):
    res = {}
    cells = [(c, d) for c in CAPACITIES for d in DEMANDS]
    pairs = pairs.sort_values(["capacity", "demand", "seed"]).reset_index(drop=True)
    counters = {"exact_sign_combinations": 0, "bootstrap_resamples": 0, "global_sign_flips": 0, "omnibus_permutations": 0}

    # 6.1 exact sign test: all 45 (KPI, cell) vectors at once
    cols = []
    for k in KPIS:
        for c, d in cells:
            cols.append(pairs[(pairs.capacity == c) & (pairs.demand == d)][f"D_{k}"].to_numpy())
    Dmat = torch.tensor(np.column_stack(cols), dtype=torch.float64, device=device)
    counts, _ = exact_sign_counts_gpu(Dmat, device)
    counts = counts.cpu().numpy()
    counters["exact_sign_combinations"] = N_EXACT * Dmat.shape[1]
    degenerate = (Dmat == 0).all(dim=0).cpu().numpy()
    p_exact = np.where(degenerate, 1.0, counts / N_EXACT)
    res["exact_counts"] = {(k, c, d): int(counts[i * 9 + j]) for i, k in enumerate(KPIS) for j, (c, d) in enumerate(cells)}
    log("6.1 exact sign tests done on GPU")

    # 6.2 bootstrap CIs on original-scale differences
    rows = []
    for i, k in enumerate(KPIS):
        for j, (c, d) in enumerate(cells):
            sub = pairs[(pairs.capacity == c) & (pairs.demand == d)]
            do = torch.tensor(sub[f"d_orig_{k}"].to_numpy(), dtype=torch.float64, device=device)
            means = []
            for start in range(0, B_BOOT, BOOT_BATCH):
                idx = torch.randint(0, 20, (BOOT_BATCH, 20), generator=g, device=device)
                means.append(do[idx].mean(dim=1))
            means = torch.cat(means)
            q = torch.quantile(means, torch.tensor([0.025, 0.975], dtype=torch.float64, device=device)).cpu().numpy()
            counters["bootstrap_resamples"] += B_BOOT
            dnp = sub[f"d_orig_{k}"].to_numpy()
            better = dnp > 1e-9 if k in HIGHER_IS_BETTER else dnp < -1e-9
            equal = np.abs(dnp) < 1e-9
            rows.append({"kpi": k, "capacity": c, "demand": d, "mean_diff": dnp.mean(), "median_diff": np.median(dnp),
                         "ic95_low": q[0], "ic95_high": q[1], "n_better": int(better.sum()), "n_equal": int(equal.sum()),
                         "n_worse": int(20 - better.sum() - equal.sum()), "p_exact": p_exact[i * 9 + j],
                         "degenerate": bool(degenerate[i * 9 + j])})
    paired = pd.DataFrame(rows)
    paired["p_holm"] = np.nan
    for k in KPIS:
        msk = paired.kpi == k
        paired.loc[msk, "p_holm"] = multipletests(paired.loc[msk, "p_exact"].values, method="holm")[1]
    paired = paired[["kpi", "capacity", "demand", "mean_diff", "median_diff", "ic95_low", "ic95_high", "n_better",
                     "n_equal", "n_worse", "p_exact", "p_holm", "degenerate"]]
    log("6.2 bootstrap intervals done on GPU")

    # 6.3 global effect
    glob = []
    for k in KPIS:
        D = torch.tensor(pairs[f"D_{k}"].to_numpy(), dtype=torch.float64, device=device)
        T = D.mean().item()
        thr = abs(T) - 1e-9 * max(1.0, abs(T))
        cnt = torch.zeros((), dtype=torch.int64, device=device)
        for _ in range(0, N_GLOBAL, GLOBAL_BATCH):
            s = 1.0 - 2.0 * torch.randint(0, 2, (GLOBAL_BATCH, 180), generator=g, device=device).to(torch.float64)
            stats = (s @ D) / 180
            cnt += (stats.abs() >= thr).sum()
        counters["global_sign_flips"] += N_GLOBAL
        cnt = int(cnt.item())
        do = pairs[f"d_orig_{k}"].to_numpy()
        glob.append({"kpi": k, "n_pairs": 180, "T_mean_D_transformed": T, "mean_d_orig": do.mean(),
                     "median_d_orig": np.median(do), "n_extreme": cnt, "N_resamples": N_GLOBAL,
                     "p_permutation": (1 + cnt) / (1 + N_GLOBAL)})
    glob = pd.DataFrame(glob)
    log("6.3 global sign-flip tests done on GPU")

    # 6.4 omnibus interaction
    omni = []
    for k in KPIS:
        Ynp = np.zeros((20, 3, 3))
        for a_i, c in enumerate(CAPACITIES):
            for b_i, d in enumerate(DEMANDS):
                Ynp[:, a_i, b_i] = pairs[(pairs.capacity == c) & (pairs.demand == d)].sort_values("seed")[f"D_{k}"].to_numpy()
        Y = torch.tensor(Ynp, dtype=torch.float64, device=device)
        Fc, Fd, Fi, sse = omni_F(Y)
        F_obs = np.array([Fc.item(), Fd.item(), Fi.item()])
        sse = sse.item()
        ss_scale = float(((Y - Y.mean()) ** 2).sum().item())
        is_na = sse <= 1e-12 * max(1.0, ss_scale)
        # statsmodels cross-check
        dd = pd.DataFrame({"D": Ynp.reshape(-1),
                           "seed": np.repeat(SEEDS, 9),
                           "capacity": np.tile(np.repeat(CAPACITIES, 3), 20),
                           "demand": np.tile(DEMANDS, 60)})
        mod = smf.ols("D ~ C(capacity)*C(demand) + C(seed)", data=dd).fit()
        at = anova_lm(mod, typ=2)
        F_sm = np.array([at.loc["C(capacity)", "F"], at.loc["C(demand)", "F"], at.loc["C(capacity):C(demand)", "F"]])
        P_sm = np.array([at.loc["C(capacity)", "PR(>F)"], at.loc["C(demand)", "PR(>F)"], at.loc["C(capacity):C(demand)", "PR(>F)"]])
        check(f"[{k}] 6.4.3 statsmodels df_resid == 152", 152, mod.df_resid, int(round(mod.df_resid)) == 152)
        if is_na:
            check(f"[{k}] 6.4.3 tensor F == statsmodels F (rtol 1e-8)", "SS_err > 0", f"SS_err = {sse}", True, abort=False)
            CHECKS[-1]["result"] = "NA"
        else:
            ok = bool(np.allclose(F_obs, F_sm, rtol=1e-8, atol=0))
            check(f"[{k}] 6.4.3 tensor F == statsmodels F (rtol 1e-8)", F_sm.tolist(), F_obs.tolist(), ok)
        ge = torch.zeros(3, dtype=torch.int64, device=device)
        if not is_na:
            Yflat = Y.reshape(20, 9)
            F_obs_t = torch.tensor(F_obs, dtype=torch.float64, device=device)
            for _ in range(0, B_OMNI, OMNI_BATCH):
                perm = torch.rand(OMNI_BATCH, 20, 9, generator=g, device=device).argsort(dim=2)
                Yp = torch.gather(Yflat.expand(OMNI_BATCH, 20, 9), 2, perm).reshape(OMNI_BATCH, 20, 3, 3)
                fc, fd, fi, _ = omni_F(Yp)
                Fp = torch.stack([fc, fd, fi], dim=1)
                ge += (Fp >= F_obs_t[None, :]).sum(dim=0)
            counters["omnibus_permutations"] += B_OMNI
        ge = ge.cpu().numpy()
        for t_i, term in enumerate(["scenario:capacity", "scenario:demand", "scenario:demand:capacity"]):
            omni.append({"kpi": k, "term": term,
                         "F_observed": np.nan if is_na else F_obs[t_i],
                         "p_permutation": np.nan if is_na else (1 + ge[t_i]) / (1 + B_OMNI),
                         "F_parametric_D": F_sm[t_i], "p_parametric_D": P_sm[t_i], "SS_err": sse,
                         "note": "NA: SS_err == 0" if is_na else ""})
    omni = pd.DataFrame(omni)
    log("6.4 omnibus permutation tests done on GPU")
    return paired, glob, omni, counters, res


# ----------------------------------------------------------------------------
# 5. Figures
# ----------------------------------------------------------------------------
def fig_interaction(df, k):
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.4), sharey=True)
    y = f"y_{k}"
    for ax, c in zip(axes, CAPACITIES):
        for s, col, lab, off in ((SCENARIOS[0], COL_BASE, "baseline", -0.03), (SCENARIOS[1], COL_G, "G (global selection)", 0.03)):
            mu, lo, hi = [], [], []
            for d in DEMANDS:
                m, _, l, h = tci(df[(df.scenario == s) & (df.capacity == c) & (df.demand == d)][y].values)
                mu.append(m); lo.append(m - l); hi.append(h - m)
            x = np.arange(3) + off
            ax.errorbar(x, mu, yerr=[lo, hi], color=col, marker="o", capsize=4, lw=2, label=lab)
        ax.set_xticks(range(3)); ax.set_xticklabels([str(d) for d in DEMANDS])
        ax.set_xlabel("Mean demand [RTI/day]"); ax.set_title(f"Screening capacity = {c} UL/day")
        ax.grid(alpha=0.3)
    axes[0].set_ylabel(Y_LABEL[k]); axes[0].legend(loc="best", fontsize=9)
    fig.suptitle(f"{KPI_NAME[k]}: scenario x demand, by screening capacity")
    fig.tight_layout()
    fig.savefig(OUT / f"fig_interaction_{k}.png", dpi=170); plt.close(fig)


def fig_resid(k, fitted, resid):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    st.probplot(resid, dist="norm", plot=axes[0])
    axes[0].set_title("Normal Q-Q plot of residuals"); axes[0].get_lines()[0].set_markersize(3)
    axes[1].scatter(fitted, resid, s=8, color=COL_G, alpha=0.7)
    axes[1].axhline(0, color="black", lw=1); axes[1].set_xlabel("Fitted value"); axes[1].set_ylabel("Residual")
    axes[1].set_title("Residuals vs fitted values")
    for ax in axes: ax.grid(alpha=0.3)
    fig.suptitle(f"{KPI_NAME[k]} ({Y_LABEL[k]}): residual diagnostics")
    fig.tight_layout(); fig.savefig(OUT / f"fig_residuals_{k}.png", dpi=170); plt.close(fig)


def fig_paired(pairs, paired, k):
    fig, ax = plt.subplots(figsize=(12, 5))
    rng = np.random.default_rng(SEED)
    labels = []
    for j, (c, d) in enumerate([(c, d) for c in CAPACITIES for d in DEMANDS]):
        v = pairs[(pairs.capacity == c) & (pairs.demand == d)][f"d_orig_{k}"].to_numpy()
        r = paired[(paired.kpi == k) & (paired.capacity == c) & (paired.demand == d)].iloc[0]
        ax.scatter(j + rng.uniform(-0.15, 0.15, len(v)), v, s=14, color=COL_G, alpha=0.6, zorder=2)
        ax.vlines(j + 0.25, r.ic95_low, r.ic95_high, color="black", lw=2.5, zorder=3)
        ax.hlines(r.mean_diff, j - 0.3, j + 0.3, color=COL_BASE, lw=2, zorder=4)
        labels.append(f"cap {c}\ndem {d}")
    ax.axhline(0, color="grey", lw=0.8)
    lin = max(1.0, float(np.nanpercentile(np.abs(pairs[f"d_orig_{k}"].to_numpy()), 10)) or 1.0)
    ax.set_yscale("symlog", linthresh=lin)
    ax.set_xticks(range(9)); ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylabel(f"G minus baseline [{KPI_UNIT[k]}] (symlog)")
    ax.set_title(f"{KPI_NAME[k]}: paired differences per cell (dots = seeds, orange = mean, black = 95% bootstrap CI)")
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout(); fig.savefig(OUT / f"fig_paired_cells_{k}.png", dpi=170); plt.close(fig)


def fig_gpu(samples):
    a = np.array(samples) if samples else np.zeros((0, 3))
    fig, ax1 = plt.subplots(figsize=(10, 4))
    if len(a):
        ax1.plot(a[:, 0], a[:, 1], color=COL_G, marker=".", label="GPU utilization [%]")
        ax2 = ax1.twinx(); ax2.plot(a[:, 0], a[:, 2], color=COL_BASE, marker=".", label="Memory used [MiB]")
        ax2.set_ylabel("Memory used [MiB]", color=COL_BASE)
    ax1.set_xlabel("Time since start of GPU stage [s]"); ax1.set_ylabel("GPU utilization [%]", color=COL_G)
    ax1.set_title("GPU usage during the permutation/bootstrap stage (nvidia-smi, 0.5 s sampling)")
    ax1.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / "fig_gpu_usage.png", dpi=170); plt.close(fig)


# ----------------------------------------------------------------------------
# 6. Report
# ----------------------------------------------------------------------------
def fmt(x, nd=3):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "NA"
    if isinstance(x, (int, np.integer)):
        return str(x)
    ax = abs(x)
    if ax != 0 and (ax < 1e-3 or ax >= 1e6):
        return f"{x:.3e}"
    return f"{x:,.{nd}f}"


def fp(p):
    if p is None or np.isnan(p):
        return "NA"
    if p == 0:
        return "< 1e-300 (underflow)"
    return f"{p:.2e}" if p < 1e-3 else f"{p:.4f}"


def md_table(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(out)


def write_report(ctx):
    L = []
    A = L.append
    A("# Task 3 ANOVA: baseline vs policy G (global selection)\n")
    A(f"Generated: {ctx['now']}. Script: `anova_task3_gpu.py`. All numbers below are taken from `output/anova_task3_tables.xlsx`.\n")
    A("## 1. Data and design\n")
    A(f"- Source file: `{ctx['src_rel']}` (copied to `input/task3_all_runs.csv`).")
    A(f"- SHA-256: `{ctx['sha']}`.")
    A("- Design: scenario (baseline, g_global_selection) x demand (5000, 7000, 9000 RTI/day) x screening capacity "
      "(15, 20, 25 UL/day) x 20 seeds (101-120, blocks) = 360 runs. The same seed uses the same demand plan in both "
      "scenarios, so observations are paired.")
    A("- Data validations (sheet `checks`):\n")
    A(md_table(pd.DataFrame(ctx["checks"])[["check", "result"]].iloc[:7]))
    A("")
    A("## 2. Method\n")
    A("- **Model (Part A, CPU, statsmodels OLS):** `y ~ C(scenario) * C(demand) * C(capacity) + C(seed)`. The seed is an "
      "additive block (randomized complete block design: every seed appears in all 18 cells). The design is balanced, "
      "so type I/II/III sums of squares coincide; type II is reported, with partial eta squared = SS_effect / "
      "(SS_effect + SS_residual). Residual df = 323.")
    A("- **Transformation:** `pool_backorders`, `producer_backorders` and `zero_stock_pct` are analysed as "
      "`log1p(x)`; `cycle_days` and `turnover` are analysed on the original scale. The three transformed KPIs have "
      "many exact zeros and very long tails (cell means differ by several orders of magnitude), so an ANOVA on the "
      "original scale would violate homogeneity of variances in an extreme way.")
    A("- **Assumptions:** Shapiro-Wilk on the 360 residuals; Brown-Forsythe (Levene, median-centred) on residuals "
      "grouped by the 18 scenario x demand x capacity cells; number of cells with zero variance in y.")
    A("- **Part B (GPU, float64, CUDA):** paired differences D = y_G - y_baseline (transformed scale) per "
      "(capacity, demand, seed). (i) Exact sign-flip test per cell enumerating all 2^20 sign vectors, statistic = "
      "mean(D), two-sided; Holm correction over the 9 cells within each KPI. (ii) Percentile bootstrap 95% CI "
      f"({B_BOOT:,} resamples) of the mean original-scale difference per cell. (iii) Global effect: Monte Carlo "
      f"sign-flip test on the 180 paired differences ({N_GLOBAL:,} resamples). (iv) Omnibus interaction test: "
      "block ANOVA of D on capacity x demand with seed blocks; within-seed permutation of the 9 cells "
      f"({B_OMNI:,} permutations), p = (1 + #{{F_perm >= F_obs}}) / (1 + B).")
    A(f"- Global random seed: {SEED} (torch CUDA generator and NumPy).\n")
    A("## 3. Results per KPI\n")
    for k in KPIS:
        tag = "primary" if k in PRIMARY else "secondary"
        A(f"### {KPI_NAME[k]} (`{k}`, {tag}; analysed as {Y_LABEL[k]})\n")
        tab = ctx["anova"][k]
        sig = tab[(tab.term != "Residual") & (tab["PR(>F)"] < 0.05)]
        A("Significant ANOVA terms (p < 0.05):\n")
        if len(sig):
            t = pd.DataFrame({"term": sig.term, "df": sig.df.astype(int), "F": sig.F.map(lambda v: fmt(v, 2)),
                              "p": sig["PR(>F)"].map(fp), "partial eta sq": sig.partial_eta_sq.map(lambda v: fmt(v, 3))})
            A(md_table(t))
        else:
            A("None.")
        ns = tab[(tab.term != "Residual") & ~(tab["PR(>F)"] < 0.05)].term.tolist()
        A(f"\nNon-significant terms: {', '.join(ns) if ns else 'none'}.\n")
        a = ctx["assump"].set_index("kpi").loc[k]
        verdict = (f"Shapiro-Wilk W = {a.shapiro_W:.4f} (p = {fp(a.shapiro_p)}); Brown-Forsythe = {a.levene_BF_stat:.3f} "
                   f"(p = {fp(a.levene_BF_p)}); cells with zero variance in y: {int(a.zero_variance_cells_of_18)} of 18. ")
        if a.approximate:
            verdict += ("At least one assumption test has p < 0.05, so the parametric tests are interpreted as "
                        "approximate and are backed by the permutation tests of Part B.")
        else:
            verdict += "Neither assumption test rejects at the 5% level."
        A(f"Assumptions: {verdict}\n")
        pc = ctx["paired"][ctx["paired"].kpi == k]
        t = pd.DataFrame({"capacity": pc.capacity, "demand": pc.demand,
                          f"mean diff G-base [{KPI_UNIT[k]}]": pc.mean_diff.map(fmt),
                          "95% bootstrap CI": [f"[{fmt(l)}, {fmt(h)}]" for l, h in zip(pc.ic95_low, pc.ic95_high)],
                          "better/equal/worse": [f"{b}/{e}/{w}" for b, e, w in zip(pc.n_better, pc.n_equal, pc.n_worse)],
                          "p exact": pc.p_exact.map(fp), "p Holm": pc.p_holm.map(fp),
                          "degenerate": pc.degenerate})
        A("Paired differences per cell (G minus baseline, original scale):\n")
        A(md_table(t))
        A("")
    A("## 4. Global effect and interaction\n")
    gl = ctx["glob"]
    A(md_table(pd.DataFrame({"KPI": gl.kpi, "mean D (transformed)": gl.T_mean_D_transformed.map(fmt),
                             "mean diff (original)": gl.mean_d_orig.map(fmt),
                             "median diff (original)": gl.median_d_orig.map(fmt),
                             "p (sign-flip, 1e6)": gl.p_permutation.map(fp)})))
    A("")
    A("Omnibus test of whether the effect of G depends on demand and/or capacity. The three p-values test the same "
      "global null hypothesis (the distribution of the G minus baseline difference is the same in the 9 cells) with "
      "different statistics, sensitive to different patterns (capacity, demand, interaction).\n")
    om = ctx["omni"]
    A(md_table(pd.DataFrame({"KPI": om.kpi, "term": om.term, "F (D)": om.F_observed.map(lambda v: fmt(v, 2)),
                             "p permutation": om.p_permutation.map(fp), "p parametric": om.p_parametric_D.map(fp),
                             "SS_err": om.SS_err.map(fmt), "note": om.note})))
    if (om.note != "").any():
        A("\nNA: the residual sum of squares of D is zero, so F is undefined and the permutation test is not run.")
    A("")
    A("## 5. Operational relevance\n")
    A("Cells considered: those where the baseline mean of `pool_backorders` is greater than 0 "
      f"({', '.join(f'({c}, {d})' for c, d in ctx['op_cells'])}; capacity, demand).\n")
    for k in KPIS:
        pc = ctx["paired"][(ctx["paired"].kpi == k)]
        pc = pc[[ (c, d) in ctx["op_cells"] for c, d in zip(pc.capacity, pc.demand)]]
        jmin, jmax = pc.mean_diff.idxmin(), pc.mean_diff.idxmax()
        A(f"- **{KPI_NAME[k]}:** mean G minus baseline difference across these {len(pc)} cells ranges from "
          f"{fmt(pc.mean_diff[jmin])} {KPI_UNIT[k]} (capacity {pc.capacity[jmin]}, demand {pc.demand[jmin]}) to "
          f"{fmt(pc.mean_diff[jmax])} {KPI_UNIT[k]} (capacity {pc.capacity[jmax]}, demand {pc.demand[jmax]}); "
          f"Holm-significant cells: {int((pc.p_holm < 0.05).sum())} of {len(pc)}.")
    A("")
    A("## 6. Limitations\n")
    deg = ctx["paired"][ctx["paired"].degenerate]
    A("- Normality and/or homogeneity of variance are only approximately satisfied where the assumption tests reject "
      "(Section 3); the parametric p-values are therefore approximate and are backed by permutation tests.")
    A(f"- Degenerate cells (all 20 paired differences exactly 0, p set to 1): {len(deg)}"
      + (": " + ", ".join(f"{r.kpi} ({r.capacity}, {r.demand})" for r in deg.itertuples()) if len(deg) else "") + ".")
    A("- The same 20 seeds are shared across all cells, so cell-level tests are not independent of each other.")
    A("- Each run simulates a single year (365 days) per seed.")
    A("- Conclusions only cover the tested ranges: demand 5000-9000 RTI/day and screening capacity 15-25 UL/day.")
    A("")
    A("## 7. GPU execution summary\n")
    for line in ctx["gpu_summary"]:
        A(f"- {line}")
    A("")
    (OUT / "resultados_anova_task3.md").write_text("\n".join(L), encoding="utf-8")


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    CSV_OUT.mkdir(parents=True, exist_ok=True)
    RUN_LOG.write_text("", encoding="utf-8")
    log("=== anova_task3_gpu.py start ===")
    log("Change history: (1) PermissionError deleting anova_input on OneDrive -> rmtree clears read-only flags and only "
        "task3_all_runs.csv is extracted from the zip; (2) TypeError in GPU monitor thread (attribute _stop shadowed "
        "threading.Thread._stop) -> renamed to _halt.")
    log(f"Python {sys.version.split()[0]}; torch {torch.__version__}; numpy {np.__version__}; pandas {pd.__version__}; "
        f"scipy {scipy.__version__}; statsmodels {statsmodels.__version__}; matplotlib {matplotlib.__version__}")

    # GPU setup
    if not torch.cuda.is_available():
        raise SystemExit("CUDA not available: this analysis requires the GPU")
    device = torch.device("cuda:0")
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.use_deterministic_algorithms(True, warn_only=True)
    np.random.seed(SEED)
    g = torch.Generator(device="cuda"); g.manual_seed(SEED)
    smi = subprocess.run(["nvidia-smi"], capture_output=True, text=True)
    if smi.returncode != 0:
        raise SystemExit(f"nvidia-smi failed: {smi.stderr}")
    GPU_LOG.write_text(smi.stdout, encoding="utf-8")
    props = torch.cuda.get_device_properties(0)
    gpu_log(f"torch.__version__ = {torch.__version__}")
    gpu_log(f"torch.version.cuda = {torch.version.cuda}")
    gpu_log(f"torch.cuda.get_device_name(0) = {torch.cuda.get_device_name(0)}")
    gpu_log(f"torch.cuda.get_device_properties(0).total_memory = {props.total_memory}")
    log(f"GPU: {torch.cuda.get_device_name(0)}; CUDA (torch) {torch.version.cuda}")
    freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True).stdout
    (HERE / "requirements_used.txt").write_text(freeze, encoding="utf-8")

    # Data
    csv = locate_input()
    sha = sha256(csv)
    src_rel = next(p for p in EXTRACT_DIR.rglob("task3_all_runs.csv") if "task3_factorial_g_dirty_only" in p.parts).relative_to(AM_REN) \
        if EXTRACT_DIR.exists() else csv.relative_to(AM_REN)
    raw = pd.read_csv(csv, encoding="utf-8")
    df = raw[["scenario", "capacity", "demand", "seed"] + KPIS + ["demand_plan_sha256", "inventory_conserved"]].copy()
    validate(df)

    df["capacity"] = pd.Categorical(df.capacity.astype(int), categories=CAPACITIES, ordered=True)
    df["demand"] = pd.Categorical(df.demand.astype(int), categories=DEMANDS, ordered=True)
    df["seed"] = pd.Categorical(df.seed.astype(int), categories=SEEDS, ordered=True)
    df["scenario"] = pd.Categorical(df.scenario, categories=SCENARIOS, ordered=True)
    for k in KPIS:
        df[f"y_{k}"] = np.log1p(df[k]) if k in LOG_KPIS else df[k].astype(float)

    # pairs
    keys = ["capacity", "demand", "seed"]
    b = df[df.scenario == "baseline"].set_index(keys).sort_index()
    gg = df[df.scenario == "g_global_selection"].set_index(keys).sort_index()
    pairs = pd.DataFrame(index=b.index)
    for k in KPIS:
        pairs[f"ybase_{k}"] = b[f"y_{k}"]
        pairs[f"yg_{k}"] = gg[f"y_{k}"]
        pairs[f"D_{k}"] = gg[f"y_{k}"] - b[f"y_{k}"]
        pairs[f"d_orig_{k}"] = gg[k] - b[k]
    pairs = pairs.reset_index()
    for c in keys:
        pairs[c] = pairs[c].astype(int)
    check("paired table has 180 rows", 180, len(pairs), len(pairs) == 180)

    # Part A
    log("Part A (CPU, statsmodels) start")
    anova_tabs, assump, resid_store = part_a(df)
    desc = descriptives(df)
    means = means_table(df)
    log("Part A done")

    # Part B (GPU)
    log("Part B (GPU) start")
    mon = GpuMonitor(); mon.start()
    torch.cuda.reset_peak_memory_stats()
    torch.cuda.synchronize(); t0 = time.perf_counter()
    paired, glob, omni, counters, res = part_b(pairs, device, g)
    torch.cuda.synchronize(); t_gpu = time.perf_counter() - t0
    time.sleep(0.6)
    mon.stop()
    max_alloc = torch.cuda.max_memory_allocated() / 2 ** 20
    arr = np.array(mon.samples, dtype=float) if mon.samples else np.full((1, 3), np.nan)
    max_util, max_mem = float(np.nanmax(arr[:, 1])), float(np.nanmax(arr[:, 2]))
    total_ops = sum(counters.values())
    log(f"Part B done in {t_gpu:.2f} s; max util {max_util}%, max mem {max_mem} MiB, max_allocated {max_alloc:.1f} MiB")
    if max_alloc <= 0:
        raise SystemExit("torch.cuda.max_memory_allocated() == 0: GPU was not used")
    check("torch.cuda.max_memory_allocated() > 0", "> 0 MiB", f"{max_alloc:.2f} MiB", max_alloc > 0)
    check("max GPU utilization during GPU stage > 0", "> 0 %", f"{max_util} % ({len(mon.samples)} samples)", max_util > 0, abort=False)
    gpu_summary = [
        f"Device: {torch.cuda.get_device_name(0)} ({props.total_memory / 2**20:.0f} MiB), torch {torch.__version__}, CUDA {torch.version.cuda}",
        f"Max GPU utilization during GPU stage (nvidia-smi, 0.5 s sampling, {len(mon.samples)} samples): {max_util:.0f} %",
        f"Max GPU memory used (nvidia-smi): {max_mem:.0f} MiB",
        f"torch.cuda.max_memory_allocated(): {max_alloc:.1f} MiB",
        f"GPU stage wall time: {t_gpu:.2f} s",
        f"Exact sign combinations evaluated: {counters['exact_sign_combinations']:,}",
        f"Bootstrap resamples: {counters['bootstrap_resamples']:,}",
        f"Global sign-flip resamples: {counters['global_sign_flips']:,}",
        f"Omnibus within-seed permutations: {counters['omnibus_permutations']:,}",
        f"Total permutations and resamples on GPU: {total_ops:,}",
    ]
    gpu_log("\n--- GPU stage summary ---")
    for line in gpu_summary:
        gpu_log(line)
    pd.DataFrame(mon.samples, columns=["t_s", "util_pct", "mem_mib"]).to_csv(CSV_OUT / "gpu_samples.csv", index=False, encoding="utf-8")

    # 6.5 CPU/GPU cross-check
    Dcell = pairs[(pairs.capacity == 15) & (pairs.demand == 7000)].sort_values("seed")["D_pool_backorders"].to_numpy()
    cnt_cpu = exact_sign_count_cpu(Dcell)
    cnt_gpu = res["exact_counts"][("pool_backorders", 15, 7000)]
    p_cpu, p_gpu = cnt_cpu / N_EXACT, cnt_gpu / N_EXACT
    log(f"6.5 cross-check pool_backorders (15, 7000): p_gpu = {p_gpu!r} ({cnt_gpu}/2^20), p_cpu = {p_cpu!r} ({cnt_cpu}/2^20)")
    check("6.5 exact sign p CPU == GPU (pool_backorders, cap 15, dem 7000)", f"diff 0 (p_cpu={p_cpu})",
          f"p_gpu={p_gpu}; diff={p_gpu - p_cpu}", p_gpu - p_cpu == 0)

    # Tables
    sheets = {"descriptives": desc}
    for k in KPIS:
        sheets[f"anova_{k}"] = anova_tabs[k]
    sheets.update({"assumptions": assump, "paired_cells": paired, "global_effect": glob,
                   "omnibus_interaction": omni, "checks": pd.DataFrame(CHECKS), "means": means})
    with pd.ExcelWriter(OUT / "anova_task3_tables.xlsx", engine="openpyxl") as xw:
        for name, t in sheets.items():
            t.to_excel(xw, sheet_name=name[:31], index=False)
            t.to_csv(CSV_OUT / f"{name}.csv", index=False, encoding="utf-8")
    log("Tables written")

    # Figures
    for k in KPIS:
        fig_interaction(df, k)
        fig_resid(k, *resid_store[k])
    for k in ["pool_backorders", "zero_stock_pct"]:
        fig_paired(pairs, paired, k)
    fig_gpu(mon.samples)
    log("Figures written")

    base_means = df[df.scenario == "baseline"].groupby(["capacity", "demand"], observed=True).pool_backorders.mean()
    op_cells = [(c, d) for c in CAPACITIES for d in DEMANDS if base_means[(c, d)] > 0]
    write_report({"now": dt.datetime.now().isoformat(timespec="seconds"), "src_rel": str(src_rel).replace("\\", "/"),
                  "sha": sha, "checks": CHECKS, "anova": anova_tabs, "assump": assump, "paired": paired,
                  "glob": glob, "omni": omni, "op_cells": op_cells, "gpu_summary": gpu_summary})
    log("Report written")
    # permutation p fingerprint for determinism check
    fp_vals = np.concatenate([paired.p_exact.values, glob.p_permutation.values, omni.p_permutation.fillna(-1).values,
                              paired.ic95_low.values, paired.ic95_high.values])
    log(f"Permutation p-value fingerprint (sha256): {hashlib.sha256(np.round(fp_vals, 15).tobytes()).hexdigest()}")
    log("=== done ===")


if __name__ == "__main__":
    main()
