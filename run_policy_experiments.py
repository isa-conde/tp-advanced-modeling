"""Run the documented policy comparison with common external demand."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path

from policy_experiments.core import (
    load_scenario,
    run_scenario,
    summarize_batch,
)


SCENARIO_MODULES = {
    "baseline": "Assignment_policy_baseline_experiment",
    "a0_aggregate": "Assignment_policy_A0",
    "a_rfid": "Assignment_policy_A",
    "r_idle_recovery": "Assignment_policy_R",
    "ar_adaptive_recovery": "Assignment_policy_AR",
    "d_coordination": "Assignment_policy_D",
    "g_global_selection": "Assignment_policy_G",
}


def parse_seeds(value):
    if ":" in value:
        start, end = (int(part) for part in value.split(":", 1))
        return list(range(start, end + 1))
    return [int(part) for part in value.split(",") if part.strip()]


def worker(module_name, seed, days, demand_mean, demand_std,
           screening_capacity, output, force):
    scenario = load_scenario(module_name)
    return run_scenario(
        scenario, seed, days, demand_mean, demand_std,
        Path(output), force, screening_capacity,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", default="101:110")
    parser.add_argument(
        "--scenarios",
        default=",".join(SCENARIO_MODULES),
        help="Comma-separated scenario names.",
    )
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--demand-mean", type=int, default=7000)
    parser.add_argument("--demand-std", type=int, default=1000)
    parser.add_argument("--screening-capacity", type=int, default=20)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument(
        "--output", type=Path,
        default=Path("policy_results/policy_comparison_7000_10seeds"),
    )
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    seeds = parse_seeds(args.seeds)
    scenario_names = [
        name.strip() for name in args.scenarios.split(",") if name.strip()
    ]
    unknown = set(scenario_names) - set(SCENARIO_MODULES)
    if unknown:
        parser.error(f"Unknown scenarios: {sorted(unknown)}")
    if len(seeds) < 10:
        print("WARNING: fewer than 10 seeds requested")

    tasks = [
        (SCENARIO_MODULES[name], seed)
        for name in scenario_names for seed in seeds
    ]
    failures = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(
                worker, module, seed, args.days, args.demand_mean,
                args.demand_std, args.screening_capacity,
                str(args.output), args.force,
            ): (module, seed)
            for module, seed in tasks
        }
        for future in as_completed(futures):
            module, seed = futures[future]
            try:
                result = future.result()
                print(f"completed {result['metadata']['scenario']} seed {seed}",
                      flush=True)
            except Exception as exc:
                failures.append({
                    "module": module, "seed": seed,
                    "error": repr(exc),
                })
                print(f"FAILED {module} seed {seed}: {exc}", flush=True)

    summarize_batch(args.output)
    manifest = {
        "seeds": seeds,
        "scenarios": scenario_names,
        "days": args.days,
        "demand_mean": args.demand_mean,
        "demand_std": args.demand_std,
        "screening_capacity_ul_per_day": args.screening_capacity,
        "workers": args.workers,
        "failures": failures,
    }
    args.output.mkdir(parents=True, exist_ok=True)
    manifest_path = args.output / "batch_manifest.json"
    if manifest_path.exists():
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        for field in (
            "days", "demand_mean", "demand_std",
            "screening_capacity_ul_per_day",
        ):
            if existing.get(field, manifest[field]) != manifest[field]:
                raise ValueError(
                    f"Existing batch has a different {field}"
                )
        manifest["seeds"] = sorted(set(existing["seeds"]) | set(seeds))
        manifest["scenarios"] = list(dict.fromkeys(
            [*existing["scenarios"], *scenario_names]
        ))
        manifest["failures"] = [
            *existing.get("failures", []), *failures
        ]
    manifest_path.write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

