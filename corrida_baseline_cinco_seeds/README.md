# Corrida baseline — cinco seeds

Registro de las cinco réplicas realizadas el 14 de diciembre de 2026 sobre el
commit `7b5edcac23579d03b80b2621f6f169ef7ebb5f9b` de `final_version_kpis`.

- Demanda media: **7.000 RTIs/día**; desviación: **1.000**.
- Horizonte: **365 días por réplica**, sin excluir warm-up; día 0 fuera de los KPIs.
- Seeds: **101, 102, 103, 104 y 105**; `PYTHONHASHSEED=0`.
- Flota: **322.800 RTIs**; screening: **20 UL/día**.
- Escenario: baseline actual; capacidades, políticas y stocks sin modificar.

## Por dónde empezar

1. [Informe completo](report.md): diagnóstico, KPIs, conclusiones y límites.
2. [Gráfico del diagnóstico](diagnostic.png).
3. [Resumen de las cinco réplicas](replications.csv).
4. [Auditoría](audit.json): las cinco réplicas pasaron conservación por tipo,
   reconciliación de KPIs y coincidencia Excel/JSON.

La versión PDF del informe se conserva localmente y no se incluye en Git.

## Resultados originales

Cada carpeta `seed_101/` a `seed_105/` contiene una corrida con:

- Excel `sim_log_*.xlsx`: Stock, Flows, Backorders, Orders y las tres tablas KPI.
- `kpis.json` y `metadata.json`: indicadores, seed, configuración, versiones y hashes.
- `daily_records.csv`, `kpi_summary.csv`, `average_inventory.csv` y `zero_stock.csv`.

Los archivos de cada corrida se copiaron sin alterar su contenido. Los registros
agregados incluyen los días del Pooler y productores por tipo, sus resúmenes,
inventarios de red y balances de pedidos/lavado. `diagnosis.json` contiene el
resumen numérico del diagnóstico.

`batch_metadata.json`, `environment.txt` y `seed_*.log` conservan la procedencia
y el entorno originales. Las rutas absolutas históricas en metadata y logs se
conservan como evidencia. En los índices `completed_runs.json` y
`replications.csv`, las rutas a resultados son relativas a esta carpeta; el CSV
también conserva `original_result_directory`.

## Código y reproducción

`codigo_utilizado/` conserva el código, requisitos y definiciones usados en las
corridas, incluido el PDF de referencia. Los hashes de esa copia coinciden con
los declarados en la metadata de cada réplica. `procedimiento_original/`
conserva los cuatro scripts de ejecución, análisis, gráfico e informe tal como
se utilizaron: sus rutas corresponden al lote original, no a esta carpeta.

Desde la raíz del repo, con el entorno preparado según `requirements.txt`, se
puede repetir una seed usando el código archivado y un destino nuevo:

```bash
.venv/bin/python corrida_baseline_cinco_seeds/codigo_utilizado/run_kpis.py --seed 101 --days 365 --excel --output results/baseline_repeticion/seed_101
```

Repetir para las otras seeds si se desea. Los nuevos resultados tendrán sus
propios IDs; esta carpeta conserva el registro de lo ya ejecutado.

`checksums_sha256.json` permite comprobar la integridad de los archivos incluidos
en Git; excluye el informe PDF local y el propio índice de hashes. Este lote
incluye únicamente las cinco corridas finales hechas con las dependencias del
repo; excluye las corridas preliminares del otro entorno.
