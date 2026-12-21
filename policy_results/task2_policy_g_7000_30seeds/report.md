# Task 2 - valor generado por Policy G frente al Baseline

## Respuesta ejecutiva

Bajo las condiciones simuladas, **Policy G redujo 99,993% el backlog promedio del Pooler y eliminó el backlog de productores y la frecuencia de stock cero** en las 30 réplicas. No aumentó capacidad: reasignó los mismos 20 slots diarios de screening usando información global del tipo y condición individual RFID.

La selección de G es provisional hasta confirmar que el Pooler puede acceder al stock almacenado todos los días. Si ese supuesto no es válido, hay que repetir Task 2 con la policy final autorizada.

## Diseño y auditoría

- Comparación pareada: 30 seeds (101-130).
- Horizonte: 365 días por réplica; demanda N(7000, 1000) truncada en cero.
- Mismo plan externo de pedidos para Baseline y G dentro de cada seed.
- Mismos cinco KPIs oficiales, flota inicial, capacidad y lógica no intervenida.
- Conservación diaria de 322.800 RTIs verificada en todas las corridas.
- Intervalos t bilaterales del 95%; la unidad estadística es la réplica.

## Resultados

| KPI | Baseline media ± SD [IC 95%] | Policy G media ± SD [IC 95%] | Mejora | IC 95% de G - Baseline | Pares mejor/igual/peor |
| --- | ---: | ---: | ---: | ---: | ---: |
| Backorders Pooler a productores [RTI] | 3.601,735 ± 9.054,874 [220,590; 6.982,881] | 0,237 ± 1,301 [-0,248; 0,723] | 3.601,498 (99,99%) | [-6.982,225; -220,771] | 28/2/0 |
| Backorders productores a RDC [RTI] | 899,937 ± 3.086,747 [-252,674; 2.052,547] | 0,000 ± 0,000 [0,000; 0,000] | 899,937 (100,00%) | [-2.052,547; 252,674] | 13/17/0 |
| Frecuencia de stock cero [%] | 0,689 ± 2,304 [-0,171; 1,549] | 0,000 ± 0,000 [0,000; 0,000] | 0,689 (100,00%) | [-1,549; 0,171] | 12/18/0 |
| Turnover [ciclos / RTI inicial] | 6,856 ± 0,083 [6,825; 6,887] | 6,867 ± 0,076 [6,839; 6,896] | 0,011 (0,16%) | [-0,005; 0,028] | 13/7/10 |
| Tiempo medio de ciclo [días] | 41,744 ± 0,609 [41,517; 41,972] | 41,639 ± 0,572 [41,425; 41,853] | 0,105 (0,25%) | [-0,378; 0,167] | 19/0/11 |

`Mejora` se expresa en la dirección deseable: reducción para backorders, stock cero y tiempo de ciclo; aumento para turnover. El porcentaje usa la media Baseline como denominador. El intervalo se calcula sobre las diferencias pareadas G - Baseline, por eso valores negativos favorecen a G en todos los KPIs salvo turnover.

G fue mejor o igual al Baseline en los tres KPIs de servicio en los 30 pares: 28/30 mejoras en backlog Pooler, 13/30 en backlog de productores y 12/30 en stock cero; los restantes fueron empates y no hubo ningún empeoramiento. G tuvo backlog Pooler distinto de cero en un único seed (7,12 RTIs promedio) y cero en los otros 29.

La reducción media del backlog Pooler tiene un IC pareado que excluye cero. Para backlog de productores y stock cero, los IC t incluyen cero por la combinación de muchos empates y pocos eventos Baseline muy grandes; sin embargo, los tests exactos de signos dan p=0,00024 y p=0,00049, respectivamente. Turnover (+0,16%) y ciclo (-0,25%) cambian poco y sus intervalos incluyen ausencia de efecto: no deben presentarse como mejoras concluyentes.

## Mecanismo y efectos adversos

G recuperó en promedio **4.497,3 UL almacenadas** por réplica y accedió al depósito en **350,7 de 365 días**. La proporción de RTIs seleccionadas que estaban sucias o rotas fue **72,69%**. Esto explica la mejora: el stock retenido compite diariamente con las llegadas y se priorizan los tipos escasos, usando condición individual como desempate.

El principal efecto adverso no aparece como deterioro de los cinco KPIs, sino como complejidad operativa: acceso casi diario al depósito, localización RFID de ULs y movimientos internos adicionales. El modelo no monetiza mano de obra, equipamiento, errores de lectura ni costo de implementación; por eso el resultado demuestra valor operacional, no rentabilidad financiera.

## Lectura estadística y limitaciones

Los intervalos pareados son la evidencia principal porque cada par comparte la misma demanda externa. La distribución tiene muchos ceros y algunos eventos extremos: por eso los intervalos t de backlog de productores y stock cero incluyen cero, aunque G nunca empeoró esos KPIs. `task2_paired_summary.csv` incluye tanto el test t de la media como el test exacto de signos, que no presupone simetría y confirma la dirección entre los pares no empatados. Magnitud, intervalo y patrón por seed deben leerse juntos.

Los intervalos t son simétricos y pueden producir límites negativos para KPIs que físicamente no pueden ser menores que cero. Esos límites son una propiedad de la aproximación estadística, no valores operativos posibles.

Cero backlog de productores y cero stockout en 30/30 réplicas G significa que no se observó el problema bajo este punto experimental; no prueba que sea imposible bajo otra demanda. El estudio cubre un solo nivel de demanda, conserva el transitorio desde el estado inicial y no incluye warm-up. Task 3 debe evaluar cuando cambia la ventaja mediante factores como demanda o capacidad de screening.

## Archivos para la presentación

- `task2_scenario_summary.csv`: media, SD, rango e IC 95% por escenario.
- `task2_paired_summary.csv`: efecto pareado, IC, tests t y de signos, efecto estandarizado y conteo de pares.
- `task2_paired_differences.csv`: valores y diferencias de cada seed.
- `task2_mechanism.json`: intensidad operativa de Policy G.
- `audit.json`: controles del diseño y de integridad.
- JSON por seed: resultados completos, metadata, hashes y diagnósticos.

## Reproducción

```powershell
.venv\Scripts\python.exe run_policy_experiments.py `
  --scenarios baseline,g_global_selection `
  --seeds 101:130 --days 365 --demand-mean 7000 --demand-std 1000 `
  --workers 3 --output policy_results\task2_policy_g_7000_30seeds

.venv\Scripts\python.exe analyze_task2.py `
  --output policy_results\task2_policy_g_7000_30seeds
```
