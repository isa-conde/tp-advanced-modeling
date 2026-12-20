# Task 3 - primera etapa: demanda con capacidad de screening fija

Esta carpeta conserva la primera etapa del diseño experimental de Task 3.
Compara `baseline` y `g_global_selection` variando la demanda media y
manteniendo fija la capacidad original de screening.

## Diseño ejecutado

- Escenarios: `baseline`, `g_global_selection`.
- Demanda media: 5.000, 7.000 y 9.000 RTI/día.
- Desviación de demanda: 1.000 RTI/día en todos los niveles.
- Capacidad de screening: 20 UL/día, valor original de
  `POOL_SCREENING_CAPACITY`.
- Seeds: 101-120, compartidas entre escenarios dentro de cada nivel.
- Horizonte: 365 días por réplica.
- Total: 120 corridas, organizadas como 60 pares Baseline-G.

Los tres niveles representan una condición de menor presión, la referencia
usada en Task 2 y una condición de mayor presión. La desviación se mantiene
constante para no confundir un cambio de media con un cambio de variabilidad.

## Auditoría al cierre

- 40 JSON y 20 pares completos por nivel de demanda.
- Cero fallas registradas en los tres `batch_manifest.json`.
- Cada par comparte el mismo hash del plan externo de demanda.
- Horizonte, media y desviación verificados en cada JSON.
- Conservación diaria de las 322.800 RTIs verificada en las 120 corridas.
- Commit registrado por las corridas:
  `712b3d8fd1ff45f3610c6e6ca8b6c5c439ff621c`.

## Reproducción

Para cada valor `DEMAND` en 5000, 7000 y 9000 se ejecutó:

```powershell
.venv\Scripts\python.exe run_policy_experiments.py `
  --scenarios baseline,g_global_selection `
  --seeds 101:120 --days 365 `
  --demand-mean DEMAND --demand-std 1000 `
  --workers 3 `
  --output policy_results\task3_factorial\capacity_20\demand_DEMAND
```

Cada nivel contiene los JSON compactos por réplica, `runs.csv`,
`scenario_summary.csv`, `paired_vs_baseline.csv` y `batch_manifest.json`.
El ANOVA y la extensión a otras capacidades quedan fuera de esta primera
etapa.
