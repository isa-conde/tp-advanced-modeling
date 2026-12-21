# Experimentos reproducibles de políticas

## Objetivo

Comparar reglas operativas sobre el baseline corregido y los cinco KPIs finales,
sin atribuir a una política diferencias causadas por pedidos externos distintos.
La primera tanda usa diez réplicas pareadas, seeds 101-110, 365 días y demanda
media 7.000 RTIs/día con desviación estándar 1.000.

Cada seed recibe un plan externo común de pedidos con el mismo productor,
cantidad, lead time y tipo base. La política D puede reemplazar el tipo porque
esa elección es precisamente su decisión. Los requisitos de lavado de las
reposiciones son reproducibles por productor, tipo y número de orden. Los demás
procesos aleatorios usan streams separados.

## Escenarios

| Escenario | Archivo ejecutable | Decisión que cambia |
| --- | --- | --- |
| Baseline | `Assignment_policy_baseline_experiment.py` | Selección aleatoria de ULs entrantes. |
| A0 | `Assignment_policy_A0.py` | Prioridad de screening por escasez agregada de stock lavado por tipo. |
| A | `Assignment_policy_A.py` | A0 más desempate por proporción individual de RTIs sucios o rotos. |
| R | `Assignment_policy_R.py` | Screening aleatorio entrante y uso de capacidad ociosa sobre stock sin lavar acumulado. |
| A+R | `Assignment_policy_AR.py` | A con RFID más recuperación mediante capacidad ociosa. |
| D | `Assignment_policy_D.py` | Elección coordinada del tipo compatible al crear el pedido del RDC. |
| G | `Assignment_policy_G.py` | Los 20 slots diarios se eligen entre ULs entrantes y stock sin lavar almacenado. |

A0 es un control necesario: `A0 vs. baseline` mide el valor de coordinar por
tipo y `A vs. A0` aísla el aporte marginal de la condición individual RFID.

R no aumenta la capacidad nominal diaria. Cuando llegan 20 o más ULs, las
políticas R y A+R no recuperan stock acumulado. Solo usan los slots que habrían
quedado libres.

G tampoco aumenta la capacidad: procesa como máximo 20 ULs por día, pero permite
que el stock almacenado compita con las llegadas incluso cuando llegan camiones.
Prioriza escasez por tipo y usa la condición individual como desempate.

## Prioridad de evaluación

1. Backorders promedio Pooler a productores.
2. Backorders promedio productores a RDC.
3. Frecuencia de stock cero.
4. Turnover y tiempo medio de ciclo como criterios secundarios.

También se guardan máximos, saldos finales, días con backlog y actividad de las
políticas. Son diagnósticos para explicar los cinco KPIs, no KPIs oficiales
adicionales.

## Ejecutar una política

```powershell
.venv/Scripts/python.exe Assignment_policy_A.py --seed 101 --days 365
```

Los demás archivos aceptan los mismos argumentos.

## Ejecutar el lote principal

```powershell
.venv/Scripts/python.exe run_policy_experiments.py `
  --seeds 101:110 `
  --days 365 `
  --demand-mean 7000 `
  --demand-std 1000 `
  --workers 2
```

Cada réplica produce un JSON con metadata, hashes de demanda y código, cinco
KPIs, perfil de inventario, stock cero por productor-tipo y diagnósticos. El
lote crea además:

- `runs.csv`: una fila por escenario y seed.
- `scenario_summary.csv`: media, desvío, mínimo y máximo por escenario.
- `paired_vs_baseline.csv`: diferencias pareadas dentro de cada seed.
- `batch_manifest.json`: configuración y fallas del lote.

No se guardan los Excel ni todos los reporters diarios de las 60 corridas en
Git. Los JSON conservan los resultados necesarios por réplica y evitan sumar
cientos de megabytes. Las corridas de diagnóstico pueden escribirse bajo
`results/`, que permanece ignorado.

## Verificación

```powershell
.venv/Scripts/python.exe -m unittest discover -s tests -v
```

Las pruebas cubren el baseline, los KPIs finales, el plan de demanda común y
las decisiones principales de A0, A, R y D.

## Task 2: Baseline vs. Policy G

La comparación final provisional usa 30 pares de réplicas, seeds 101-130, y
mantiene el horizonte, la demanda externa y los cinco KPIs de Task 1. Se ejecuta
solo Baseline y G para responder cuánto valor genera la policy elegida:

```powershell
.venv/Scripts/python.exe run_policy_experiments.py `
  --scenarios baseline,g_global_selection `
  --seeds 101:130 --days 365 --demand-mean 7000 --demand-std 1000 `
  --workers 3 --output policy_results/task2_policy_g_7000_30seeds

.venv/Scripts/python.exe analyze_task2.py `
  --output policy_results/task2_policy_g_7000_30seeds
```

`analyze_task2.py` audita el pareo y la conservación de inventario, y genera
medias, desvíos, intervalos t del 95%, diferencias pareadas, cambios
porcentuales, conteos de pares y un informe en español listo para usar como base
de la presentación. La selección de G queda sujeta a confirmar el supuesto de
acceso diario del Pooler al depósito.

