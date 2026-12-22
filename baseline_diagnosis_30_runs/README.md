# Diagnóstico del baseline corregido: 30 corridas independientes

Esta carpeta contiene 30 corridas del baseline corregido (365 días, demanda
media 7.000, desviación 1.000, screening 20 UL/día, flota 322.800 RTIs), los
gráficos de diagnóstico y el script que los genera. Sirve para ver qué falla
en el baseline, dónde y con qué variabilidad entre años, antes de comparar
políticas.

No se comparó nada en esta etapa: la seed solo identifica cada corrida. Se
hubieran podido usar 30 corridas sin seed fija; se fijó para poder repetirlas.

## Qué NO es

- No son las mismas 30 seeds de Task 2. Con el mismo número de seed, el
  diagnóstico y Task 2 dan años distintos: aquí la demanda sale de la seed
  global del modelo (`random.seed(seed)` en `run_kpis.py`); en Task 2 sale del
  plan de demanda externo de `policy_experiments/core.py`. Llamarlas "30 años
  de diagnóstico" y "30 años de comparación".
- Las seeds 101 a 105 ya existían en `corrida_baseline_cinco_seeds/` (corridas
  del 14 de diciembre). Se copian aquí para que el script sea autosuficiente.

## Cómo se generaron

| Corridas | Seeds | Fecha | Código |
| --- | --- | --- | --- |
| 5 | 101 a 105 | 14 dic 2026 | `run_kpis.py`, commit `7b5edca`, Python 3.12.7, Mesa 3.5.2, pandas 3.1.1 |
| 25 | 106 a 130 | 21 dic 2026 | `run_kpis.py`, `Assignment_code_baseline_corrected.py` de `main` en `712b3d8`, Python 3.13.18, Mesa 3.5.4, pandas 3.0.5 |

Comando de cada corrida (el runner fija `PYTHONHASHSEED=0` por sí mismo):

```bash
python run_kpis.py --seed 120 --days 365 --output results/diag/seed_120
```

El archivo `Assignment_code_baseline_corrected.py` cambió entre el 14 y el 21
de diciembre (se agregaron generadores aleatorios separados y el plan externo
de demanda para Task 2). Sin esos parámetros el modelo se comporta igual: al
repetir la seed 101 con la versión nueva se obtuvieron exactamente los mismos
KPIs que la corrida del 14 de diciembre. Las 25 corridas nuevas usaron
versiones de Python, Mesa y pandas distintas de las fijadas en
`requirements.txt`; esa misma verificación sugiere que no afecta, pero queda
registrado. Cada `metadata.json` guarda las versiones, el commit y los hashes
de los archivos fuente.

## Contenido

| Ruta | Qué es |
| --- | --- |
| `datos/seed_N/run/daily_records.csv` | Una fila por día (día 0 al 365) con stock, flujos y backorders por nodo y tipo de crate |
| `datos/seed_N/run/kpis.json` | Los 5 KPIs finales de la corrida y su inventario promedio |
| `datos/seed_N/run/metadata.json` | Seed, versiones, configuración y hashes del código |
| `analysis_30_runs.py` | Genera tablas y gráficos desde `datos/` |
| `output/` | Resultado del script (gráficos g1 a g5 y tablas) |

Los gráficos están en inglés porque se usan en la presentación:

- `g1_variability_across_runs.png`: backorders del Pooler por corrida (0 a 31.570 RTI).
- `g2_failing_type_by_run.png`: días con pedidos lavados atrasados por tipo y corrida; el tipo que falla cambia.
- `g3_typical_vs_worst_year.png`: año típico y peor año, stock lavado contra sin lavar.
- `g4_daily_washed_stock_30_years.png`: stock lavado día por día de las 30 corridas.
- `g5_share_of_years_without_washed_stock.png`: porcentaje de años sin stock lavado por día.
- `table_kpi_summary.csv`, `table_per_run.csv`, `table_per_type.csv`.

## Cómo regenerar los gráficos

Requiere `pandas`, `numpy` y `matplotlib`:

```bash
python analysis_30_runs.py datos output
```

## Resultados principales

| KPI | Media | Desvío | Mín a máx | CV | Corridas con valor 0 |
| --- | --- | --- | --- | --- | --- |
| Backorders POOL a productores [RTI] | 5.570 | 8.959 | 0 a 31.570 | 161% | 6 |
| Backorders productores a RDC [RTI] | 1.711 | 4.093 | 0 a 15.824 | 239% | 12 |
| Stock cero [%] | 1,10 | 2,22 | 0 a 8,89 | 201% | 15 |
| Turnover [ciclos/RTI] | 6,84 | 0,07 | 6,69 a 6,99 | 1% | 0 |
| Tiempo de ciclo [días] | 41,88 | 0,77 | 40,24 a 43,26 | 2% | 0 |

- Faltan cajas lavadas del tipo pedido en el Pooler; los backorders se concentran ahí.
- El tipo que falla cambia entre años: TYPE_1 en 6 corridas, TYPE_3 en 10, TYPE_2 en 13 y TYPE_4 en 14 (corridas con algún día de pedidos lavados atrasados).
- En los años malos el stock lavado de un tipo cae a cero y no se recupera mientras el sin lavar de ese tipo sigue creciendo (por ejemplo, corrida 120, TYPE_4, desde el día 95).

El informe de trabajo completo (pasos, código usado y ubicación de cada
resultado) está en el documento "RTI closed-loop supply chain: working report".
