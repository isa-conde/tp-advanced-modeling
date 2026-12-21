# Diagnóstico del baseline actual: demanda media 7.000

Fecha: 14 de diciembre de 2026. Código: `7b5edcac23579d03b80b2621f6f169ef7ebb5f9b`.
Se ejecutaron cinco réplicas independientes de 365 días, seeds 101–105, con
la configuración actual del repo: demanda media 7.000, desviación 1.000,
screening 20 UL/día y flota inicial de 322.800 RTIs. No se modificaron políticas,
capacidades ni stocks iniciales. Se incluyen todos los cierres 1–365, sin warm-up.

## Conclusión del lote

El problema observado se concentra en la **disponibilidad de cajas lavadas del
tipo requerido en el Pooler**, con predominio de **TYPE_4**. Hubo backorders del
Pooler en 3 de las cinco réplicas (seeds 101, 103, 104);
las demás no registraron atrasos. El total de cajas en la red se conserva.

La selección de ULs para recuperación por tipo y la asignación del stock lavado
son los primeros puntos operativos que conviene estudiar. Este diagnóstico ubica
el problema; todavía no demuestra que una política concreta lo resuelva ni
cuánto valor agregaría la información individual RFID.

## Los cinco KPIs

Los valores de backlog, frecuencia, turnover y duración de cada fila pertenecen
a una réplica. El inventario, quinto perfil tabular, se presenta más abajo.
Las medias entre réplicas dan el mismo peso a cada seed; no se tratan los 1.825
días como observaciones independientes para inferencia.

| Seed | Backorders POOL → PRO [RTI] | Backorders PRO → RDC [RTI] | Stock cero [%] | Turnover | Ciclo [días] |
| --- | --- | --- | --- | --- | --- |
| 101 | 3.560,55 | 62,96 | 0,253 | 6,780 | 41,56 |
| 102 | 0,00 | 0,00 | 0,000 | 6,772 | 42,38 |
| 103 | 12.981,92 | 2.543,18 | 2,466 | 6,810 | 40,47 |
| 104 | 3.330,96 | 2,07 | 0,000 | 6,851 | 42,05 |
| 105 | 0,00 | 0,00 | 0,000 | 6,842 | 42,44 |
| Media de réplicas | 3.974,68 | 521,64 | 0,544 | 6,811 | 41,78 |

La variabilidad del servicio es alta. En la seed 103, el máximo diario
de backorders de productores fue 29.287 RTIs,
con una racha de 72 días con saldo
vencido positivo. Cerró el año con 29.287 RTIs
vencidas pendientes. La media anual no muestra por sí sola esa evolución.

No se calcula cumplimiento en plazo: faltan los registros de entregas por pedido
necesarios para ese sexto indicador. El tiempo de ciclo incluye solamente ciclos
completados; un ciclo más corto no implica automáticamente mejor servicio.

## Dónde aparece el faltante

El 100 % del backlog del Pooler
correspondió a pedidos que requieren lavado. TYPE_4 explica el 81,6 %
de sus RTI-días de atraso. No se observaron backorders del Pooler para pedidos
sin requisito de lavado. En la seed 104 predominaron TYPE_1 y TYPE_3,
por lo que el diagnóstico no justifica fijar una prioridad permanente a TYPE_4:
el tipo crítico puede cambiar entre réplicas.

| Tipo | Stock lavado medio | Stock sin lavar medio | Backorders lavados medios | Días con atraso / 1.825 |
| --- | --- | --- | --- | --- |
| TYPE_1 | 25.329 | 21.727 | 360,33 | 114 |
| TYPE_2 | 28.152 | 16.548 | 32,11 | 26 |
| TYPE_3 | 24.002 | 22.760 | 337,32 | 94 |
| TYPE_4 | 17.898 | 31.120 | 3.244,93 | 420 |

Se observaron 654 combinaciones seed–día–tipo con
backorders que requerían lavado. En el 100 %
de ellas había stock **sin lavar del mismo tipo**, y en el
100 % había stock
**lavado de otros tipos**. Las medias condicionales fueron
55.410 y
62.309 RTIs, respectivamente.

Esto muestra un desajuste entre tipo y condición de la disponibilidad: sumar todo
el inventario del Pooler oculta el faltante. El stock sin lavar incluye ULs que
hicieron bypass del screening; su acumulación **no es una cola de tratamiento**.
Tampoco puede sustituir una entrega que exige lavado según las reglas actuales.

Los atrasos a RDC se concentran a su vez en los pares con TYPE_4
(99,9 % de los RTI-días de backlog de productores):

| Productor | Tipo | Backorders medios [RTI] | Observaciones de stock cero |
| --- | --- | --- | --- |
| PRO_7 | TYPE_4 | 211,00 | 43 |
| PRO_2 | TYPE_4 | 200,17 | 44 |
| PRO_3 | TYPE_4 | 110,05 | 42 |
| PRO_7 | TYPE_1 | 0,41 | 0 |

El stock cero total fue 129 sobre
23725 observaciones compatibles productor–tipo–día.
Backorders y stock cero son distintos: el Pooler entrega después de que los
productores intentan cumplir pedidos, por lo que puede quedar saldo vencido y
stock positivo al mismo cierre. La coincidencia por tipo es evidencia de una
restricción compartida; los reporters agregados no trazan cada pedido atrasado
a una entrega concreta del Pooler.

## Recuperación y disponibilidad

El screening utilizó en promedio el 92,05 % de
los slots nominales durante el año. En este baseline se procesa solo lo que se
selecciona del retorno entrante; los camiones llegan en múltiplos de 33 UL,
frente a una capacidad de selección de 20 UL. Por eso se llenan los 20 slots en
los días con retorno y quedan sin usar en los días sin retorno. No hay una cola
de recuperación que llene esos días automáticamente.

Con lead time de procesamiento de un día, el buffer del cierre anterior permite
reconstruir cuántas RTIs pasan a stock lavado hoy. El balance se verificó contra
los stocks diarios. Estas son medias de cantidades anuales entre las cinco seeds:

| Tipo | Lavado recuperado en el año | Lavado despachado | Pedido lavado con vencimiento en el año | Lavado usado para pedidos sin requisito de lavado |
| --- | --- | --- | --- | --- |
| TYPE_1 | 281.680 | 277.360 | 257.400 | 19.960 |
| TYPE_2 | 389.880 | 386.120 | 356.400 | 29.720 |
| TYPE_3 | 384.440 | 379.480 | 361.680 | 17.800 |
| TYPE_4 | 284.000 | 286.720 | 294.360 | 8.760 |

La última columna representa stock lavado consumido como alternativa para
pedidos sin requisito de lavado. Se obtiene del balance físico menos las
unidades entregadas a pedidos que sí lo exigían, considerando el backlog final.
Sirve para estudiar la asignación de ese recurso; su existencia no demuestra
que reservarlo mejore el servicio total, porque podría trasladar atrasos a otros
pedidos.

## Inventario y retorno

| Nodo/grupo | Inventario medio [RTI] | % de flota |
| --- | --- | --- |
| Pooler | 191.217 | 59,24 |
| Productores | 111.516 | 34,55 |
| RDC (retorno) | 3.214 | 1,00 |
| RPOS (exhibición + vacíos) | 16.852 | 5,22 |

Durante los faltantes lavados, quedó inventario del mismo tipo en RDC en el
85,5 % de las
observaciones, con media condicional de
708 RTIs. El total retenido en RDC
al cierre se mantuvo por debajo de un camión de 6.600 RTIs. Hay evidencia de
espera por consolidación, pero esta coincidencia no demuestra que priorizar el
retorno resuelva el faltante de lavado: sigue existiendo el procesamiento y la
competencia por slots. No se elige una política de retorno a partir de este dato.

## Próximo paso justificado

1. Inspeccionar en las seeds con atraso la trayectoria de stock lavado y pedidos
   por tipo, especialmente TYPE_4, y la selección de ULs para recuperación.
2. Formular una regla candidata que responda a ese faltante y conserve las
   capacidades actuales. Distinguir prioridad por disponibilidad agregada del
   aporte adicional de información individual.
3. Antes de medir mejoras, preparar demanda externa común para baseline y
   candidato. No basta repetir una seed global si cambia el consumo aleatorio.
4. Comparar después ambos escenarios y la variabilidad entre réplicas. Las cinco
   seeds de este diagnóstico identifican el lugar del problema, pero no dan una
   estimación precisa de su frecuencia poblacional ni una mejora atribuible a RFID.

El PDF se utilizó como referencia para las preguntas de diagnóstico. Sus medias
anteriores no se mezclaron con estas corridas. La demanda 10.000 queda fuera de
este lote y se reserva para el diseño experimental/ANOVA.

## Verificación y reproducción

Se creó un `.venv` limpio con `requirements.txt`; `pip check` y las 15 pruebas
pasaron. Las cinco corridas tienen las mismas versiones, configuración y hashes
de fuente. Se verificaron los 366 registros, ausencia de negativos, conservación
diaria de la flota por tipo, coincidencia Excel/JSON y recálculo de KPIs desde
CSV. También se reconcilió demanda con vencimiento en el año menos despachos con
el saldo vencido del cierre final. Ver [auditoría](audit.json),
[metadata del lote](batch_metadata.json) y [entorno](environment.txt).

El lote preliminar realizado en otro entorno está en una carpeta separada y
no integra estos resultados. La figura se genera aparte con matplotlib; la
simulación y el análisis numérico usan el entorno fijado por el repo.

Para repetir cada corrida con nuevos destinos exclusivos:

```bash
.venv/bin/python run_kpis.py --seed 101 --days 365 --excel --output results/baseline_7000_repeat/seed_101
```

Repetir para seeds 102–105. La configuración de demanda es la constante 7.000 del
baseline. Los scripts empleados se conservan en `procedimiento_original/` como evidencia
sin modificar; sus rutas corresponden al destino original del lote. La copia
exacta del modelo, runner, dependencias y definiciones está en `codigo_utilizado/`.
Para ejecutar una nueva réplica desde la raíz de este repo, usar el runner de
esa copia y un destino nuevo, tal como se explica en `README.md`.

## Evidencia

- [KPIs y evolución por réplica](replications.csv).
- [Stock y backorders diarios del Pooler por tipo](pool_type_days.csv).
- [Stock y backorders diarios por productor–tipo](producer_type_days.csv).
- [Resumen por tipo del Pooler](pool_type_summary.csv).
- [Resumen por productor–tipo](producer_type_summary.csv).
- [Inventario por grupo](network_inventory.csv).
- [Pedidos y balance de lavado por tipo](orders_by_type.csv).

- Seed 101: [20261214T154502_282817Z_69a40a46](seed_101/20261214T154502_282817Z_69a40a46/kpis.json).
- Seed 102: [20261214T154502_259980Z_41de953c](seed_102/20261214T154502_259980Z_41de953c/kpis.json).
- Seed 103: [20261214T154502_275656Z_9cb1a434](seed_103/20261214T154502_275656Z_9cb1a434/kpis.json).
- Seed 104: [20261214T154729_201321Z_a26b49a3](seed_104/20261214T154729_201321Z_a26b49a3/kpis.json).
- Seed 105: [20261214T154732_440070Z_d17ec2a6](seed_105/20261214T154732_440070Z_d17ec2a6/kpis.json).

![Diagnóstico del baseline](diagnostic.png)
