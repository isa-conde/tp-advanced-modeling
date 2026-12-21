# Task 3 - diseño factorial completo

Esta carpeta conserva las corridas del diseño experimental de Task 3.
Compara `baseline` y `g_global_selection` variando la demanda media y la
capacidad diaria de screening.

## Diseño ejecutado

- Escenarios: `baseline`, `g_global_selection`.
- Demanda media: 5.000, 7.000 y 9.000 RTI/día.
- Desviación de demanda: 1.000 RTI/día en todos los niveles.
- Capacidad de screening: 15, 20 y 25 UL/día. El nivel 20 es el valor
  original de `POOL_SCREENING_CAPACITY`; 15 y 25 representan una variación
  simétrica de -25% y +25%.
- Seeds: 101-120, compartidas entre escenarios dentro de cada nivel.
- Horizonte: 365 días por réplica.
- Total: 360 corridas, organizadas como 180 pares Baseline-G y nueve celdas
  factoriales.

Los tres niveles de demanda representan una condición de menor presión, la
referencia usada en Task 2 y una condición de mayor presión. La desviación se
mantiene constante para no confundir un cambio de media con un cambio de
variabilidad. Los niveles de capacidad permiten estudiar si el valor de G
cambia cuando el recurso es escaso, base o ampliado.

## Auditoría al cierre

- 40 JSON y 20 pares completos en cada combinación demanda-capacidad.
- Cero fallas registradas en los nueve `batch_manifest.json`.
- Cada par comparte el mismo hash del plan externo de demanda.
- Horizonte, media y desviación verificados en cada JSON.
- Horizonte, demanda y capacidad verificados para cada celda.
- Conservación diaria de las 322.800 RTIs verificada en las 360 corridas.
- Las corridas de capacidad 20 fueron generadas desde el commit
  `712b3d8fd1ff45f3610c6e6ca8b6c5c439ff621c`, con la capacidad fija original.
- Las corridas de capacidades 15 y 25 fueron generadas desde el commit
  `6f6c8d1`, que registra la capacidad en cada JSON y manifiesto.

## Reproducción

Para cada `CAPACITY` en 15, 20 y 25 y cada `DEMAND` en 5000, 7000 y 9000 se
ejecutó:

```powershell
.venv\Scripts\python.exe run_policy_experiments.py `
  --scenarios baseline,g_global_selection `
  --seeds 101:120 --days 365 `
  --demand-mean DEMAND --demand-std 1000 `
  --screening-capacity CAPACITY `
  --workers 3 `
  --output policy_results\task3_factorial\capacity_CAPACITY\demand_DEMAND
```

Cada nivel contiene los JSON compactos por réplica, `runs.csv`,
`scenario_summary.csv`, `paired_vs_baseline.csv` y `batch_manifest.json`.
El ANOVA y la interpretación de resultados se realizan en una etapa posterior.
