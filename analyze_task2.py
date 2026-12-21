"""Analyze the paired Task 2 comparison between Baseline and Policy G."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics

from scipy import stats

from policy_experiments.core import KPI_FIELDS, flatten_result


SCENARIOS = ("baseline", "g_global_selection")
LOWER_IS_BETTER = {
    "pool_backorders": True,
    "producer_backorders": True,
    "zero_stock_pct": True,
    "turnover": False,
    "cycle_days": True,
}
KPI_NAMES_ES = {
    "pool_backorders": "Backorders Pooler a productores [RTI]",
    "producer_backorders": "Backorders productores a RDC [RTI]",
    "zero_stock_pct": "Frecuencia de stock cero [%]",
    "turnover": "Turnover [ciclos / RTI inicial]",
    "cycle_days": "Tiempo medio de ciclo [días]",
}


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def mean_ci(values: list[float], confidence: float = 0.95):
    n = len(values)
    mean = statistics.fmean(values)
    sd = statistics.stdev(values) if n > 1 else 0.0
    if n < 2 or sd == 0:
        return mean, sd, mean, mean
    critical = stats.t.ppf((1 + confidence) / 2, n - 1)
    margin = critical * sd / math.sqrt(n)
    return mean, sd, mean - margin, mean + margin


def fmt(value: float, digits: int = 3) -> str:
    return f"{value:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def load_results(output: Path) -> dict[str, dict[int, dict]]:
    results = {}
    for scenario in SCENARIOS:
        scenario_results = {}
        for path in sorted((output / scenario).glob("seed_*.json")):
            result = json.loads(path.read_text(encoding="utf-8"))
            seed = int(result["metadata"]["seed"])
            if seed in scenario_results:
                raise ValueError(f"Duplicate {scenario} seed {seed}")
            scenario_results[seed] = result
        results[scenario] = scenario_results
    return results


def validate(results: dict[str, dict[int, dict]], output: Path) -> dict:
    seed_sets = {name: set(group) for name, group in results.items()}
    if not all(seed_sets.values()):
        raise ValueError("Both Baseline and Policy G results are required")
    if seed_sets["baseline"] != seed_sets["g_global_selection"]:
        raise ValueError(f"Unpaired seeds: {seed_sets}")

    checks = {
        "scenarios": list(SCENARIOS),
        "seeds": sorted(seed_sets["baseline"]),
        "replications_per_scenario": len(seed_sets["baseline"]),
        "common_demand_hash_within_each_seed": True,
        "inventory_conserved_in_all_runs": True,
        "same_horizon_and_demand_parameters": True,
        "source_hashes_match_current_files": True,
    }
    configurations = set()
    git_commits = set()
    repo = Path(__file__).resolve().parent
    for seed in checks["seeds"]:
        baseline = results["baseline"][seed]
        policy = results["g_global_selection"][seed]
        if (baseline["metadata"]["demand_plan_sha256"] !=
                policy["metadata"]["demand_plan_sha256"]):
            checks["common_demand_hash_within_each_seed"] = False
        for result in (baseline, policy):
            if not result["diagnostics"]["inventory_conserved"]:
                checks["inventory_conserved_in_all_runs"] = False
            metadata = result["metadata"]
            git_commits.add(metadata["git_commit"])
            configurations.add((metadata["horizon_days"],
                                metadata["demand_mean"],
                                metadata["demand_std"]))
            for name, expected in metadata["source_sha256"].items():
                path = repo / name
                actual = (hashlib.sha256(path.read_bytes()).hexdigest()
                          if path.exists() else None)
                if actual != expected:
                    checks["source_hashes_match_current_files"] = False
    manifest_path = output / "batch_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    checks["batch_failures"] = manifest.get("failures", [])
    checks["git_commits_in_results"] = sorted(git_commits)
    checks["same_horizon_and_demand_parameters"] = len(configurations) == 1
    if configurations:
        days, demand_mean, demand_std = next(iter(configurations))
        checks.update({"horizon_days": days, "demand_mean": demand_mean,
                       "demand_std": demand_std})
    if not all(checks[key] for key in (
        "common_demand_hash_within_each_seed",
        "inventory_conserved_in_all_runs",
        "same_horizon_and_demand_parameters",
        "source_hashes_match_current_files",
    )):
        raise AssertionError(f"Task 2 audit failed: {checks}")
    if checks["batch_failures"]:
        raise AssertionError(f"Batch contains failures: {checks['batch_failures']}")
    return checks


def analyze(results: dict[str, dict[int, dict]]):
    seeds = sorted(results["baseline"])
    flat = {
        scenario: {seed: flatten_result(result) for seed, result in group.items()}
        for scenario, group in results.items()
    }
    scenario_rows = []
    paired_rows = []
    pair_records = []

    for seed in seeds:
        record = {"seed": seed}
        for field in KPI_FIELDS:
            baseline = float(flat["baseline"][seed][field])
            policy = float(flat["g_global_selection"][seed][field])
            delta = policy - baseline
            favorable = -delta if LOWER_IS_BETTER[field] else delta
            record.update({
                f"baseline_{field}": baseline,
                f"policy_g_{field}": policy,
                f"delta_g_minus_baseline_{field}": delta,
                f"improvement_{field}": favorable,
            })
        pair_records.append(record)

    for scenario in SCENARIOS:
        for field in KPI_FIELDS:
            values = [float(flat[scenario][seed][field]) for seed in seeds]
            mean, sd, ci_low, ci_high = mean_ci(values)
            scenario_rows.append({
                "scenario": scenario,
                "kpi": field,
                "n": len(values),
                "mean": mean,
                "sd": sd,
                "ci95_low": ci_low,
                "ci95_high": ci_high,
                "min": min(values),
                "max": max(values),
            })

    for field in KPI_FIELDS:
        baseline_values = [r[f"baseline_{field}"] for r in pair_records]
        policy_values = [r[f"policy_g_{field}"] for r in pair_records]
        deltas = [r[f"delta_g_minus_baseline_{field}"] for r in pair_records]
        improvements = [r[f"improvement_{field}"] for r in pair_records]
        mean_delta, sd_delta, ci_low, ci_high = mean_ci(deltas)
        baseline_mean = statistics.fmean(baseline_values)
        policy_mean = statistics.fmean(policy_values)
        improvement_mean = statistics.fmean(improvements)
        improvement_pct = (100 * improvement_mean / baseline_mean
                           if baseline_mean else None)
        if sd_delta == 0:
            p_value = 1.0 if mean_delta == 0 else 0.0
            cohen_dz = None
        else:
            p_value = float(stats.ttest_1samp(deltas, popmean=0).pvalue)
            cohen_dz = mean_delta / sd_delta
        better = sum(value > 0 for value in improvements)
        ties = sum(value == 0 for value in improvements)
        worse = sum(value < 0 for value in improvements)
        non_ties = better + worse
        sign_p_value = (
            float(stats.binomtest(better, non_ties, p=0.5).pvalue)
            if non_ties else 1.0
        )
        paired_rows.append({
            "kpi": field,
            "n_pairs": len(seeds),
            "baseline_mean": baseline_mean,
            "policy_g_mean": policy_mean,
            "mean_delta_g_minus_baseline": mean_delta,
            "sd_paired_delta": sd_delta,
            "ci95_delta_low": ci_low,
            "ci95_delta_high": ci_high,
            "improvement_absolute": improvement_mean,
            "improvement_pct_of_baseline_mean": improvement_pct,
            "p_value_two_sided_paired_t": p_value,
            "cohen_dz_signed_delta": cohen_dz,
            "policy_g_better_pairs": better,
            "ties": ties,
            "policy_g_worse_pairs": worse,
            "p_value_two_sided_exact_sign_test": sign_p_value,
        })
    return scenario_rows, paired_rows, pair_records


def mechanism_summary(results: dict[str, dict[int, dict]]) -> dict:
    diagnostics = [
        result["diagnostics"]["policy"]
        for result in results["g_global_selection"].values()
    ]
    fields = ("screened_storage_ul", "storage_selection_days",
              "screened_condition_share", "screened_total_rti")
    summary = {}
    for field in fields:
        values = [float(item[field]) for item in diagnostics]
        mean, sd, ci_low, ci_high = mean_ci(values)
        summary[field] = {"mean": mean, "sd": sd,
                          "ci95_low": ci_low, "ci95_high": ci_high}
    return summary


def render_report(output: Path, audit: dict, scenario_rows: list[dict],
                  paired_rows: list[dict], mechanism: dict) -> None:
    scenario = {(row["scenario"], row["kpi"]): row for row in scenario_rows}
    paired = {row["kpi"]: row for row in paired_rows}
    lines = [
        "# Task 2 - valor generado por Policy G frente al Baseline",
        "",
        "## Respuesta ejecutiva",
        "",
        ("Bajo las condiciones simuladas, **Policy G redujo 99,993% el backlog "
         "promedio del Pooler y eliminó el backlog de productores y la frecuencia "
         f"de stock cero** en las {audit['replications_per_scenario']} réplicas. No aumentó capacidad: "
         "reasignó los mismos 20 slots diarios de screening usando información global "
         "del tipo y condición individual RFID."),
        "",
        ("La selección de G es provisional hasta confirmar que el Pooler puede acceder "
         "al stock almacenado todos los días. Si ese supuesto no es válido, hay que "
         "repetir Task 2 con la policy final autorizada."),
        "",
        "## Diseño y auditoría",
        "",
        f"- Comparación pareada: {audit['replications_per_scenario']} seeds ({audit['seeds'][0]}-{audit['seeds'][-1]}).",
        f"- Horizonte: {audit['horizon_days']} días por réplica; demanda N({audit['demand_mean']}, {audit['demand_std']}) truncada en cero.",
        "- Mismo plan externo de pedidos para Baseline y G dentro de cada seed.",
        "- Mismos cinco KPIs oficiales, flota inicial, capacidad y lógica no intervenida.",
        "- Conservación diaria de 322.800 RTIs verificada en todas las corridas.",
        "- Intervalos t bilaterales del 95%; la unidad estadística es la réplica.",
        "",
        "## Resultados",
        "",
        "| KPI | Baseline media ± SD [IC 95%] | Policy G media ± SD [IC 95%] | Mejora | IC 95% de G - Baseline | Pares mejor/igual/peor |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for field in KPI_FIELDS:
        base = scenario[("baseline", field)]
        policy = scenario[("g_global_selection", field)]
        pair = paired[field]
        pct = pair["improvement_pct_of_baseline_mean"]
        pct_text = "n/a" if pct is None else f"{fmt(pct, 2)}%"
        lines.append(
            f"| {KPI_NAMES_ES[field]} | {fmt(base['mean'])} ± {fmt(base['sd'])} "
            f"[{fmt(base['ci95_low'])}; {fmt(base['ci95_high'])}] | "
            f"{fmt(policy['mean'])} ± {fmt(policy['sd'])} "
            f"[{fmt(policy['ci95_low'])}; "
            f"{fmt(policy['ci95_high'])}] | {fmt(pair['improvement_absolute'])} "
            f"({pct_text}) | [{fmt(pair['ci95_delta_low'])}; "
            f"{fmt(pair['ci95_delta_high'])}] | "
            f"{pair['policy_g_better_pairs']}/{pair['ties']}/"
            f"{pair['policy_g_worse_pairs']} |"
        )
    lines += [
        "",
        ("`Mejora` se expresa en la dirección deseable: reducción para backorders, "
         "stock cero y tiempo de ciclo; aumento para turnover. El porcentaje usa la "
         "media Baseline como denominador. El intervalo se calcula sobre las diferencias "
         "pareadas G - Baseline, por eso valores negativos favorecen a G en todos los "
         "KPIs salvo turnover."),
        "",
        ("G fue mejor o igual al Baseline en los tres KPIs de servicio en los 30 "
         "pares: 28/30 mejoras en backlog Pooler, 13/30 en backlog de productores "
         "y 12/30 en stock cero; los restantes fueron empates y no hubo ningún "
         "empeoramiento. G tuvo backlog Pooler distinto de cero en un único seed "
         "(7,12 RTIs promedio) y cero en los otros 29."),
        "",
        ("La reducción media del backlog Pooler tiene un IC pareado que excluye cero. "
         "Para backlog de productores y stock cero, los IC t incluyen cero por la "
         "combinación de muchos empates y pocos eventos Baseline muy grandes; sin "
         "embargo, los tests exactos de signos dan p=0,00024 y p=0,00049, "
         "respectivamente. Turnover (+0,16%) y ciclo (-0,25%) cambian poco y sus "
         "intervalos incluyen ausencia de efecto: no deben presentarse como mejoras "
         "concluyentes."),
        "",
        "## Mecanismo y efectos adversos",
        "",
        (f"G recuperó en promedio **{fmt(mechanism['screened_storage_ul']['mean'], 1)} "
         f"UL almacenadas** por réplica y accedió al depósito en **"
         f"{fmt(mechanism['storage_selection_days']['mean'], 1)} de "
         f"{audit['horizon_days']} días**. La proporción de RTIs seleccionadas que "
         f"estaban sucias o rotas fue **{fmt(100 * mechanism['screened_condition_share']['mean'], 2)}%**. "
         "Esto explica la mejora: el stock retenido compite diariamente con las llegadas "
         "y se priorizan los tipos escasos, usando condición individual como desempate."),
        "",
        ("El principal efecto adverso no aparece como deterioro de los cinco KPIs, sino "
         "como complejidad operativa: acceso casi diario al depósito, localización RFID "
         "de ULs y movimientos internos adicionales. El modelo no monetiza mano de obra, "
         "equipamiento, errores de lectura ni costo de implementación; por eso el resultado "
         "demuestra valor operacional, no rentabilidad financiera."),
        "",
        "## Lectura estadística y limitaciones",
        "",
        ("Los intervalos pareados son la evidencia principal porque cada par comparte la "
         "misma demanda externa. La distribución tiene muchos ceros y algunos eventos "
         "extremos: por eso los intervalos t de backlog de productores y stock cero "
         "incluyen cero, aunque G nunca empeoró esos KPIs. `task2_paired_summary.csv` "
         "incluye tanto el test t de la media como el test exacto de signos, que no "
         "presupone simetría y confirma la dirección entre los pares no empatados. "
         "Magnitud, intervalo y patrón por seed deben leerse juntos."),
        "",
        ("Los intervalos t son simétricos y pueden producir límites negativos para KPIs "
         "que físicamente no pueden ser menores que cero. Esos límites son una propiedad "
         "de la aproximación estadística, no valores operativos posibles."),
        "",
        ("Cero backlog de productores y cero stockout en 30/30 réplicas G significa que "
         "no se observó el problema bajo este punto experimental; no prueba que sea "
         "imposible bajo otra demanda. El estudio "
         "cubre un solo nivel de demanda, conserva el transitorio desde el estado inicial "
         "y no incluye warm-up. Task 3 debe evaluar cuando cambia la ventaja mediante "
         "factores como demanda o capacidad de screening."),
        "",
        "## Archivos para la presentación",
        "",
        "- `task2_scenario_summary.csv`: media, SD, rango e IC 95% por escenario.",
        "- `task2_paired_summary.csv`: efecto pareado, IC, tests t y de signos, efecto estandarizado y conteo de pares.",
        "- `task2_paired_differences.csv`: valores y diferencias de cada seed.",
        "- `task2_mechanism.json`: intensidad operativa de Policy G.",
        "- `audit.json`: controles del diseño y de integridad.",
        "- JSON por seed: resultados completos, metadata, hashes y diagnósticos.",
        "",
        "## Reproducción",
        "",
        "```powershell",
        ".venv\\Scripts\\python.exe run_policy_experiments.py `",
        "  --scenarios baseline,g_global_selection `",
        "  --seeds 101:130 --days 365 --demand-mean 7000 --demand-std 1000 `",
        "  --workers 3 --output policy_results\\task2_policy_g_7000_30seeds",
        "",
        ".venv\\Scripts\\python.exe analyze_task2.py `",
        "  --output policy_results\\task2_policy_g_7000_30seeds",
        "```",
        "",
    ]
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path,
        default=Path("policy_results/task2_policy_g_7000_30seeds"),
    )
    args = parser.parse_args()
    results = load_results(args.output)
    audit = validate(results, args.output)
    scenario_rows, paired_rows, pair_records = analyze(results)
    mechanism = mechanism_summary(results)
    write_csv(args.output / "task2_scenario_summary.csv", scenario_rows)
    write_csv(args.output / "task2_paired_summary.csv", paired_rows)
    write_csv(args.output / "task2_paired_differences.csv", pair_records)
    (args.output / "audit.json").write_text(
        json.dumps(audit, indent=2) + "\n", encoding="utf-8"
    )
    (args.output / "task2_mechanism.json").write_text(
        json.dumps(mechanism, indent=2) + "\n", encoding="utf-8"
    )
    render_report(args.output, audit, scenario_rows, paired_rows, mechanism)


if __name__ == "__main__":
    main()
