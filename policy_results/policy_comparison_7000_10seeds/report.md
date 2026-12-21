# Comparación de políticas - demanda media 7.000

## Alcance

Se completaron 70 corridas: siete escenarios por diez seeds (101-110), con 365
días por réplica, demanda media 7.000 RTIs/día y desviación estándar 1.000.
Los seis escenarios originales usan el commit
`2c9330a8eeb71beffcf9f7f999e12fa28ef994f2`. La policy G usa
`f2cf9977da8d151cb6f768b557bd54def03a27d6`, que agrega únicamente su clase
de decisión y una optimización equivalente de cálculo.

Los escenarios comparados son baseline, A0 agregada, A con desempate RFID, R de
recuperación con capacidad ociosa, A+R, D de coordinación y G de selección
global. Los pedidos externos son comunes dentro de cada seed. D conserva
productor, cantidad y lead time, pero puede elegir otro tipo compatible porque
esa elección es su política.

## Auditoría

- 70 de 70 corridas terminadas.
- 10 réplicas completas por escenario.
- Cero fallas registradas en el manifiesto.
- Conservación diaria de las 322.800 RTIs en todas las corridas.
- Un único hash de demanda por seed, compartido por los siete escenarios.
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
| G global | 0,00 | 0,00 | 0,000 | 6,8702 | 41,5933 |

Estos valores son descriptivos. La selección final debe usar las diferencias
pareadas por seed, su variabilidad y los saldos finales, no solamente esta tabla.

## Comparación final

A+R y G son los únicos escenarios con cero backlog y cero stockout en las diez
seeds. G tiene un tiempo de ciclo medio 0,176 días menor que A+R, equivalente a
4,2 horas. La diferencia pareada favorece a G en 9 de 10 seeds; su intervalo
t del 95% es [-0,269; -0,082] días. La diferencia de turnover es 0,000054 y su
intervalo incluye cero, por lo que no se interpreta como una mejora relevante.

La policy final recomendada para el modelo es **G global**, bajo el supuesto
confirmado de que el Pooler puede acceder al depósito diariamente. Mantiene el
servicio perfecto de A+R y obtiene el menor ciclo medio. A+R queda como
alternativa parsimoniosa: logra el mismo servicio con mucha menos intervención
sobre el depósito.

G seleccionó, en promedio, 4.519 UL almacenadas por réplica y accedió al
depósito en 353,7 días. A+R recuperó 502 UL almacenadas durante 25,1 días
ociosos. G elevó la proporción seleccionada con condición sucia o rota de
71,13% a 72,95%. La mejora adicional es real en el modelo, pero requiere una
operación diaria considerablemente más compleja.

R también casi elimina el backlog. A y A0 eliminan el backlog de productores y
el stockout, pero conservan faltantes pequeños en el Pooler. D mejora el
baseline, aunque queda por detrás de las policies de screening.

El aporte marginal del desempate individual en A es pequeño: A reduce el
backlog medio del Pooler 11,45 RTIs frente a A0, con 8 seeds empatadas y un
intervalo pareado del 95% [-29,35; 6,45]. La mayor justificación de RFID aparece
en G, donde la condición individual se usa sobre todo el depósito accesible.

R usó, en promedio, 486 UL de capacidad ociosa durante 24,3 días por réplica.
A+R usó 502 UL durante 25,1 días. D cambió el tipo base planificado en 42,69% de
las líneas de pedido.

No se agregó un KPI oficial nuevo. Los máximos, saldos finales, días con backlog
y actividad de screening se guardan como diagnósticos para explicar los cinco
KPIs existentes.

## Integridad de los KPIs

No se modificaron `record_daily_kpis()`, `calculate_kpis()` ni las fórmulas
de inventario, backorders, stock cero, turnover o ciclo. Se agregó
infraestructura para inyectar agentes de policy, reutilizar planes de demanda y
separar streams aleatorios. Con los parámetros predeterminados, el baseline
conserva su lógica operativa.

## Archivos

- `runs.csv`: las 70 corridas, una por fila.
- `scenario_summary.csv`: media, desvío, mínimo y máximo por escenario.
- `paired_vs_baseline.csv`: diferencias por policy y seed contra baseline.
- `final_paired_summary.csv`: comparaciones directas A vs. A0 y G vs. A+R.
- `batch_manifest.json`: configuración y estado del lote.
- Subcarpetas por escenario: un JSON completo por seed.

Las medias de este lote no deben mezclarse con el baseline anterior de cinco
seeds: este experimento usa nuevos planes externos comunes diseñados para la
comparación pareada. El baseline fue ejecutado nuevamente dentro del mismo
protocolo.
