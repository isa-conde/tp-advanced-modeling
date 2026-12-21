"""Shared policy components and reproducible experiment runner.

The operational model and KPI definitions remain in
Assignment_code_baseline_corrected. This module supplies policy-specific agent
subclasses, common external demand, separated random streams and compact
per-replication results.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import importlib
import json
from pathlib import Path
import random
import statistics
import subprocess
from typing import Optional

import Assignment_code_baseline_corrected as b


@dataclass(frozen=True)
class Scenario:
    name: str
    description: str
    pooler_cls: type = b.Pooler_Agent
    rdc_cls: type = b.RDC_Agent
    source_file: Optional[str] = None


def _derived_seed(seed: int, stream: str) -> int:
    value = hashlib.sha256(f"{seed}:{stream}".encode("utf-8")).digest()
    return int.from_bytes(value[:8], "big")


def make_rng_streams(seed: int):
    """Create independent streams so policy calls cannot alter external demand."""
    names = ("initial", "demand", "wash", "condition", "screening",
             "operations", "policy")
    return {name: random.Random(_derived_seed(seed, name)) for name in names}


def make_washing_requirement(seed: int):
    """Return a stable requirement for the nth order of a producer/type pair."""
    threshold = b.WASHING_REQUIREMENT_RATE

    def requirement(producer_id, crate_type, sequence):
        key = f"{seed}:wash:{producer_id}:{crate_type.name}:{sequence}"
        value = hashlib.sha256(key.encode("utf-8")).digest()
        draw = int.from_bytes(value[:8], "big") / 2**64
        return draw < threshold

    return requirement


def generate_demand_plan(seed: int, days: int, demand_mean: int,
                         demand_std: int):
    """Generate exogenous orders once, before any scenario is simulated."""
    rng = random.Random(_derived_seed(seed, "external-demand-plan"))
    plan = {}
    for day in range(1, days + 1):
        total_demand = max(0, int(rng.gauss(demand_mean, demand_std)))
        remaining = total_demand
        orders = []
        while remaining > 0:
            quantity = min(remaining, rng.randint(500, 1000))
            remainder = remaining - quantity
            if 0 < remainder < 100:
                quantity += remainder
            remaining -= quantity
            producer = rng.choice(b.PRODUCERS)
            orders.append({
                "producer_id": producer["id"],
                "crate_type": rng.choice(producer["compatible_crates"]),
                "quantity": quantity,
                "lead_time": rng.randint(1, 3),
            })
        plan[day] = orders
    return plan


def demand_plan_hash(plan) -> str:
    payload = json.dumps(plan, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class PolicyPoolerBase(b.Pooler_Agent):
    """Policy-aware Pooler with mechanism diagnostics."""

    def __init__(self, model, pool_id):
        super().__init__(model, pool_id)
        if not hasattr(model, "policy_diagnostics"):
            model.policy_diagnostics = {
                "screened_incoming_ul": 0,
                "screened_idle_ul": 0,
                "screened_by_type": {ct.name: 0 for ct in b.CrateType},
                "screened_dirty_or_broken_rti": 0,
                "screened_total_rti": 0,
                "idle_capacity_days_used": 0,
            }
        self.incoming_screened_this_step = 0

    def _condition_share(self, ul):
        if not ul.rtis:
            return 0.0
        return sum(rti.dirty or rti.broken for rti in ul.rtis) / len(ul.rtis)

    def _scarcity_inputs(self):
        open_washed = {
            ct: sum(order.quantity for order in self.order_book
                    if order.crate_type == ct and order.needs_washed is True)
            for ct in b.CrateType
        }
        pipeline = {
            ct: sum(ul.crate_type == ct for ul in self.processing_buffer)
            for ct in b.CrateType
        }
        available = {
            ct: len(self.washed_stock_pool[ct]) + pipeline[ct]
            for ct in b.CrateType
        }
        return open_washed, available

    def _adaptive_select(self, candidates, quantity, use_condition):
        """Allocate slots dynamically; each selection updates type coverage."""
        remaining = list(candidates)
        selected = []
        open_washed, virtual_available = self._scarcity_inputs()
        while remaining and len(selected) < quantity:
            def priority(ul):
                ct = ul.crate_type
                scarcity = ((open_washed[ct] + b.TRUCK_CAPACITY)
                            / (virtual_available[ct] + 1))
                condition = self._condition_share(ul) if use_condition else 0.0
                return scarcity, condition

            chosen = max(remaining, key=priority)
            remaining.remove(chosen)
            selected.append(chosen)
            virtual_available[chosen.crate_type] += 1
        return selected

    def _record_screening(self, selected, source):
        diagnostics = self.model.policy_diagnostics
        diagnostics[f"screened_{source}_ul"] += len(selected)
        for ul in selected:
            diagnostics["screened_by_type"][ul.crate_type.name] += 1
            diagnostics["screened_dirty_or_broken_rti"] += sum(
                rti.dirty or rti.broken for rti in ul.rtis
            )
            diagnostics["screened_total_rti"] += len(ul.rtis)

    def _queue_for_processing(self, selected, current_step, source):
        for ul in selected:
            self.processing_buffer.append(ul)
            self.processing_times[ul.id] = current_step
            for rti in ul.rtis:
                rti.under_processing = True
        self._record_screening(selected, source)

    def screen_uls(self, uls, current_step):
        """Baseline random incoming screening, with diagnostics for Policy R."""
        quantity = min(len(uls), b.POOL_SCREENING_CAPACITY)
        selected = (self.model.screening_rng.sample(uls, quantity)
                    if quantity else [])
        selected_ids = {ul.id for ul in selected}
        bypass = [ul for ul in uls if ul.id not in selected_ids]
        self._queue_for_processing(selected, current_step, "incoming")
        for ul in bypass:
            self.unwashed_stock_pool[ul.crate_type].append(ul)
        self.incoming_screened_this_step += len(selected)

    def recover_with_idle_capacity(self, use_condition=True):
        slots = max(0, b.POOL_SCREENING_CAPACITY
                    - self.incoming_screened_this_step)
        if not slots:
            return
        candidates = [
            ul for stock in self.unwashed_stock_pool.values() for ul in stock
        ]
        if not candidates:
            return
        selected = self._adaptive_select(
            candidates, min(slots, len(candidates)), use_condition
        )
        for ul in selected:
            self.unwashed_stock_pool[ul.crate_type].remove(ul)
        self._queue_for_processing(selected, self.model.steps, "idle")
        if selected:
            self.model.policy_diagnostics["idle_capacity_days_used"] += 1


class AggregateAdaptivePooler(PolicyPoolerBase):
    """A0: scarcity-aware type selection without individual condition data."""

    def screen_uls(self, uls, current_step):
        quantity = min(len(uls), b.POOL_SCREENING_CAPACITY)
        selected = self._adaptive_select(uls, quantity, use_condition=False)
        selected_ids = {ul.id for ul in selected}
        bypass = [ul for ul in uls if ul.id not in selected_ids]
        self._queue_for_processing(selected, current_step, "incoming")
        for ul in bypass:
            self.unwashed_stock_pool[ul.crate_type].append(ul)
        self.incoming_screened_this_step += len(selected)


class RFIDAdaptivePooler(PolicyPoolerBase):
    """A: A0 plus an individual dirty/broken share tie-break."""

    def screen_uls(self, uls, current_step):
        quantity = min(len(uls), b.POOL_SCREENING_CAPACITY)
        selected = self._adaptive_select(uls, quantity, use_condition=True)
        selected_ids = {ul.id for ul in selected}
        bypass = [ul for ul in uls if ul.id not in selected_ids]
        self._queue_for_processing(selected, current_step, "incoming")
        for ul in bypass:
            self.unwashed_stock_pool[ul.crate_type].append(ul)
        self.incoming_screened_this_step += len(selected)


class IdleRecoveryPooler(PolicyPoolerBase):
    """R: baseline incoming selection plus recovery on otherwise idle days."""

    def step(self):
        self.recover_with_idle_capacity(use_condition=True)
        super().step()
        self.incoming_screened_this_step = 0


class AdaptiveRecoveryPooler(RFIDAdaptivePooler):
    """A+R: adaptive incoming screening and idle-capacity recovery."""

    def step(self):
        self.recover_with_idle_capacity(use_condition=True)
        super().step()
        self.incoming_screened_this_step = 0


class CoordinatedRDC(b.RDC_Agent):
    """D: select a compatible type using producer and Pooler positions."""

    def select_order_crate_type(self, producer, planned_crate_type, quantity):
        scores = {}
        pool = self.model.pool_agent
        for ct in producer.product.compatible_crates:
            physical = len(producer.forward_stock_pro[ct])
            inbound = producer.on_order_from_pool[ct]
            pending = sum(order.quantity for order in producer.order_book
                          if order.crate_type == ct)
            producer_net = physical + inbound - pending - quantity

            washed = len(pool.washed_stock_pool[ct]) * b.UL_SIZE
            unwashed = len(pool.unwashed_stock_pool[ct]) * b.UL_SIZE
            processing = sum(
                len(ul.rtis) for ul in pool.processing_buffer
                if ul.crate_type == ct
            )
            committed = sum(
                order.quantity * b.UL_SIZE for order in pool.order_book
                if order.crate_type == ct
            )
            washed_committed = sum(
                order.quantity * b.UL_SIZE for order in pool.order_book
                if order.crate_type == ct and order.needs_washed is True
            )

            exclusive_reserve = 0
            for other in self.model.producers:
                if other is producer or ct not in other.compatible_crates:
                    continue
                if len(other.compatible_crates) == 1:
                    exclusive_reserve += max(
                        0,
                        b.PRO_REORDER_POINT
                        - len(other.forward_stock_pro[ct])
                        - other.on_order_from_pool[ct],
                    )

            total_net = (washed + unwashed + processing - committed
                         - exclusive_reserve)
            washed_net = washed + processing - washed_committed
            scores[ct] = (producer_net, min(total_net, washed_net),
                          total_net, washed_net)

        best_score = max(scores.values())
        tied = [ct for ct, score in scores.items() if score == best_score]
        selected = self.model.policy_rng.choice(tied)
        diagnostics = getattr(self.model, "policy_diagnostics", None)
        if diagnostics is None:
            diagnostics = self.model.policy_diagnostics = {
                "coordinated_type_choices": 0,
                "changed_planned_type": 0,
            }
        diagnostics["coordinated_type_choices"] += 1
        diagnostics["changed_planned_type"] += int(selected != planned_crate_type)
        return selected


def build_model(scenario: Scenario, seed: int, days: int,
                demand_mean: int, demand_std: int):
    plan = generate_demand_plan(seed, days, demand_mean, demand_std)
    model = b.CLSC_Model(
        pooler_cls=scenario.pooler_cls,
        rdc_cls=scenario.rdc_cls,
        external_demand_plan=plan,
        rng_streams=make_rng_streams(seed),
        washing_requirement_fn=make_washing_requirement(seed),
        policy_name=scenario.name,
    )
    return model, plan


def _number(value):
    try:
        if value != value:
            return None
    except TypeError:
        pass
    if value is None:
        return None
    if hasattr(value, "item"):
        value = value.item()
    return value


def _source_hash(path):
    path = Path(path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git_commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def run_scenario(scenario: Scenario, seed: int, days: int,
                 demand_mean: int, demand_std: int, output: Path,
                 force: bool = False,
                 screening_capacity: Optional[int] = None):
    """Run and save one compact, auditable replication."""
    if screening_capacity is None:
        screening_capacity = b.POOL_SCREENING_CAPACITY
    if screening_capacity <= 0:
        raise ValueError("screening_capacity must be positive")
    b.POOL_SCREENING_CAPACITY = screening_capacity
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    result_path = output / scenario.name / f"seed_{seed}.json"
    if result_path.exists() and not force:
        existing = json.loads(result_path.read_text(encoding="utf-8"))
        existing_capacity = existing["metadata"].get(
            "screening_capacity_ul_per_day"
        )
        if existing_capacity not in (None, screening_capacity):
            raise ValueError(
                f"Existing result has screening capacity "
                f"{existing_capacity}, requested {screening_capacity}"
            )
        return existing
    result_path.parent.mkdir(parents=True, exist_ok=True)

    model, plan = build_model(
        scenario, seed, days, demand_mean, demand_std
    )
    for _ in range(days):
        model.step()

    summary, inventory, zero_stock = model.calculate_kpis()
    kpis = {
        row["KPI"]: _number(row["Value"])
        for row in summary.to_dict("records")
    }
    daily = model.datacollector.get_model_vars_dataframe().iloc[1:]
    pool_columns = [
        column for column in daily
        if column.startswith("Backorders|POOL_")
    ]
    producer_columns = [
        column for column in daily
        if column.startswith("Backorders|PRO_")
    ]
    pool_backlog = daily[pool_columns].sum(axis=1)
    producer_backlog = daily[producer_columns].sum(axis=1)
    stock_columns = [
        column for column in daily if column.startswith("Stock|")
    ]
    fleet_by_day = daily[stock_columns].sum(axis=1)
    inventory_conserved = bool(
        (fleet_by_day == model.initial_rti_count).all()
    )
    if not inventory_conserved:
        raise AssertionError(
            f"RTI fleet is not conserved in {scenario.name} seed {seed}"
        )
    diagnostics = {
        "inventory_conserved": inventory_conserved,
        "initial_rti_fleet": int(model.initial_rti_count),
        "minimum_daily_rti_fleet": int(fleet_by_day.min()),
        "maximum_daily_rti_fleet": int(fleet_by_day.max()),
        "pool_backorder_days": int((pool_backlog > 0).sum()),
        "pool_backorder_peak": int(pool_backlog.max()),
        "pool_backorder_final": int(pool_backlog.iloc[-1]),
        "pool_backorder_last30": float(pool_backlog.tail(30).mean()),
        "producer_backorder_days": int((producer_backlog > 0).sum()),
        "producer_backorder_peak": int(producer_backlog.max()),
        "producer_backorder_final": int(producer_backlog.iloc[-1]),
        "producer_backorder_last30": float(producer_backlog.tail(30).mean()),
        "external_demand_total": sum(
            order["quantity"] for orders in plan.values() for order in orders
        ),
        "external_order_lines": sum(len(orders) for orders in plan.values()),
    }
    policy_diagnostics = getattr(model, "policy_diagnostics", {})
    if policy_diagnostics.get("screened_total_rti"):
        policy_diagnostics["screened_condition_share"] = (
            policy_diagnostics["screened_dirty_or_broken_rti"]
            / policy_diagnostics["screened_total_rti"]
        )
    diagnostics["policy"] = policy_diagnostics

    repo = Path(__file__).resolve().parents[1]
    source_files = {
        "Assignment_code_baseline_corrected.py":
            repo / "Assignment_code_baseline_corrected.py",
        "policy_experiments/core.py": Path(__file__).resolve(),
    }
    if scenario.source_file:
        source_files[Path(scenario.source_file).name] = Path(
            scenario.source_file
        ).resolve()

    result = {
        "metadata": {
            "scenario": scenario.name,
            "description": scenario.description,
            "seed": seed,
            "horizon_days": days,
            "demand_mean": demand_mean,
            "demand_std": demand_std,
            "screening_capacity_ul_per_day": screening_capacity,
            "demand_plan_sha256": demand_plan_hash(plan),
            "git_commit": _git_commit(),
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "source_sha256": {
                name: _source_hash(path)
                for name, path in source_files.items()
            },
        },
        "kpis": kpis,
        "average_inventory": json.loads(
            inventory.to_json(orient="records")
        ),
        "zero_stock_by_producer_type": json.loads(
            zero_stock.to_json(orient="records")
        ),
        "diagnostics": diagnostics,
    }
    result_path.write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return result


KPI_FIELDS = {
    "pool_backorders":
        "Average Backorders - POOL to Producers [RTI]",
    "producer_backorders":
        "Average Backorders - Producers to RDC [RTI]",
    "zero_stock_pct": "Zero-Stock Frequency [%]",
    "turnover": "RTI Turnover [completed cycles / initial RTI]",
    "cycle_days": "Average Cycle Time [days / completed cycle]",
}


def flatten_result(result):
    row = {
        "scenario": result["metadata"]["scenario"],
        "seed": result["metadata"]["seed"],
        "demand_mean": result["metadata"]["demand_mean"],
        "screening_capacity_ul_per_day": result["metadata"].get(
            "screening_capacity_ul_per_day", b.POOL_SCREENING_CAPACITY
        ),
        "demand_plan_sha256":
            result["metadata"]["demand_plan_sha256"],
    }
    for short, label in KPI_FIELDS.items():
        row[short] = result["kpis"][label]
    for key, value in result["diagnostics"].items():
        if key != "policy":
            row[key] = value
    policy = result["diagnostics"].get("policy", {})
    for key, value in policy.items():
        if not isinstance(value, dict):
            row[f"policy_{key}"] = value
    return row


def write_csv(path, rows):
    rows = list(rows)
    if not rows:
        return
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def summarize_batch(output: Path):
    """Create run, scenario and paired-baseline tables from saved JSON."""
    output = Path(output)
    results = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(output.glob("*/seed_*.json"))
    ]
    rows = [flatten_result(result) for result in results]
    for seed in sorted({int(row["seed"]) for row in rows}):
        hashes = {
            row["demand_plan_sha256"] for row in rows
            if int(row["seed"]) == seed
        }
        if len(hashes) != 1:
            raise AssertionError(
                f"Seed {seed} does not share one common demand plan"
            )
    write_csv(output / "runs.csv", rows)

    numeric = list(KPI_FIELDS) + [
        "pool_backorder_final", "producer_backorder_final",
        "pool_backorder_peak", "producer_backorder_peak",
    ]
    scenarios = sorted({row["scenario"] for row in rows})
    summary_rows = []
    for scenario in scenarios:
        group = [row for row in rows if row["scenario"] == scenario]
        record = {"scenario": scenario, "replications": len(group)}
        for field in numeric:
            values = [float(row[field]) for row in group
                      if row.get(field) not in (None, "")]
            if values:
                record[f"{field}_mean"] = statistics.fmean(values)
                record[f"{field}_sd"] = (
                    statistics.stdev(values) if len(values) > 1 else 0.0
                )
                record[f"{field}_min"] = min(values)
                record[f"{field}_max"] = max(values)
        summary_rows.append(record)
    write_csv(output / "scenario_summary.csv", summary_rows)

    baseline = {
        int(row["seed"]): row for row in rows
        if row["scenario"] == "baseline"
    }
    paired = []
    for row in rows:
        seed = int(row["seed"])
        if row["scenario"] == "baseline" or seed not in baseline:
            continue
        record = {"scenario": row["scenario"], "seed": seed}
        for field in numeric:
            if row.get(field) is not None and baseline[seed].get(field) is not None:
                record[f"delta_{field}"] = (
                    float(row[field]) - float(baseline[seed][field])
                )
        paired.append(record)
    write_csv(output / "paired_vs_baseline.csv", paired)
    return rows, summary_rows, paired


def scenario_cli(scenario: Scenario):
    parser = argparse.ArgumentParser(description=scenario.description)
    parser.add_argument("--seed", type=int, default=101)
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--demand-mean", type=int,
                        default=b.RDC_DAILY_DEMAND_MEAN)
    parser.add_argument("--demand-std", type=int,
                        default=b.RDC_DAILY_DEMAND_STD)
    parser.add_argument("--screening-capacity", type=int,
                        default=b.POOL_SCREENING_CAPACITY)
    parser.add_argument(
        "--output", type=Path,
        default=Path("results/policy_experiments/single"),
    )
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    result = run_scenario(
        scenario, args.seed, args.days, args.demand_mean,
        args.demand_std, args.output, args.force,
        args.screening_capacity,
    )
    print(json.dumps(result["kpis"], indent=2))


def load_scenario(module_name: str):
    return importlib.import_module(module_name).SCENARIO

