# Comparación de políticas - demanda media 7.000

## Alcance

Se completaron 60 corridas: seis escenarios por diez seeds (101-110), con 365
días por réplica, demanda media 7.000 RTIs/día y desviación estándar 1.000.
Todas las corridas usan el commit
`2c9330a8eeb71beffcf9f7f999e12fa28ef994f2`.

Los escenarios comparados son baseline, A0 agregada, A con desempate RFID, R de
recuperación con capacidad ociosa, A+R y D de coordinación. Los pedidos externos
son comunes dentro de cada seed. D conserva productor, cantidad y lead time,
pero puede elegir otro tipo compatible porque esa elección es su política.

## Auditoría

- 60 de 60 corridas terminadas.
- 10 réplicas completas por escenario.
- Cero fallas registradas en el manifiesto.
- Conservación diaria de las 322.800 RTIs en todas las corridas.
- Un único hash de demanda por seed, compartido por los seis escenarios.
- Resultados individuales, metadata y hashes de fuente guardados en JSON.

## Medias descriptivas entre réplicas

| Escenario | Backorders Pooler | Backorders productores | Stock cero [%] | Turnover | Ciclo [días] |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline | 3.114,25 | 671,50 | 0,504 | 6,8655 | 41,7805 |
| A0 agregada | 39,45 | 0,00 | 0,000 | 6,8700 | 42,1564 |
| A RFID | 28,00 | 0,00 | 0,000 | 6,8701 | 42,1252 |
| R | 8,22 | 0,00 | 0,000 | 6,8700 | 42,0910 |
| A+R | 0,00 | 0,00 | 0,000 | 6,8701 | 41,7690 |
| D | 1.837,32 | 155,98 | 0,251 | 6,8664 | 41,6281 |

Estos valores son descriptivos. La selección final debe usar las diferencias
pareadas por seed, su variabilidad y los saldos finales, no solamente esta tabla.

## Lectura preliminar

A+R es el único escenario con cero backlog y cero stockout en las diez seeds.
R también casi elimina el backlog. A y A0 eliminan el backlog de productores y
el stockout, pero conservan faltantes pequeños en el Pooler. La diferencia entre
A y A0 es reducida, por lo que el aporte marginal del desempate individual RFID
debe evaluarse con cuidado. D mejora el baseline, pero queda por detrás de las
políticas que actúan directamente sobre el screening.

R usó, en promedio, 486 UL de capacidad ociosa durante 24,3 días por réplica.
A+R usó 502 UL durante 25,1 días. D cambió el tipo base planificado en 42,69% de
las líneas de pedido.

No se agregó un KPI oficial nuevo. Los máximos, saldos finales, días con backlog
y actividad de screening se guardan como diagnósticos para explicar los cinco
KPIs existentes.

## Archivos

- `runs.csv`: las 60 corridas, una por fila.
- `scenario_summary.csv`: media, desvío, mínimo y máximo por escenario.
- `paired_vs_baseline.csv`: diferencias por policy y seed contra baseline.
- `batch_manifest.json`: configuración y estado del lote.
- Subcarpetas por escenario: un JSON completo por seed.

Las medias de este lote no deben mezclarse con el baseline anterior de cinco
seeds: este experimento usa nuevos planes externos comunes diseñados para la
comparación pareada. El baseline fue ejecutado nuevamente dentro del mismo
protocolo.
