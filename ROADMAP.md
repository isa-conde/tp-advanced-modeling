# Estado y próximos pasos del assignment

La referencia vigente del grupo es [Notas TP - SdS](<docs/Notas TP - SdS.pdf>),
con estado al 2 de diciembre de 2026. Los cinco KPIs allí definidos están
implementados por Luana en esta branch. Las antiguas propuestas de métricas
y políticas de noviembre dejan de ser el plan vigente.

## Alcance de esta branch

- Original del profesor conservado en `Assignment_code_baseline.py`.
- Baseline corregido e instrumentación de Luana en `Assignment_code_baseline_corrected.py`.
- Definiciones finales en [kpi.md](kpi.md) y medición en [MEDICIONES_KPIS.md](MEDICIONES_KPIS.md).
- Runner reproducible con seed, horizonte y destino exclusivos en `run_kpis.py`.
- Excel de referencia de Luana en `kpis_baseline/`.

El PDF describe pruebas de políticas A, D, A+D, B/B2 y C/E realizadas fuera de
este checkout. Sus scripts y resultados de experimentos no están presentes en
esta branch. Sus cifras son evidencia exploratoria del documento, no salidas
reproducibles con los archivos de esta branch.

## Pendientes de medición y validación

- El sexto KPI, entregas al RDC en plazo, sigue propuesto y pendiente de adoptar
  e instrumentar. Requiere cantidades y fechas de entregas parciales.
- El inventario de RPOS se exporta agregado, como en la implementación de Luana.
  Añadir detalle individual si el diagnóstico lo requiere.
- Confirmar la interpretación del stock inicial de los productores: comienzan
  con tipos compatibles; la descripción original dice «for each crate type».
- El runner fija la seed global y el orden de hash. Para comparar políticas,
  asegurar demanda externa común: la misma seed global no basta si una política
  cambia el consumo de números aleatorios.

## Cerrar Task 1

Según el PDF, A es la candidata principal. Antes de cerrar la elección:

1. Explicar por qué baja el backlog y en algunas corridas deja más pares
   productor–tipo vacíos. Empezar con demanda alta, baseline y A, seeds 101 y 102.
2. Comparar pedidos externos por día, productor, cantidad y lead time. Reutilizar
   una secuencia común por réplica para una comparación formal; permitir la
   elección de tipo cuando sea parte de D.
3. Cruzar stock y backorders por día, productor y tipo. En el Pooler, distinguir
   disponibilidad lavada y backlog que requiere lavado. Stock sin lavar no
   equivale necesariamente a stock esperando tratamiento.
4. Aislar el aporte de RFID comparando baseline, A con prioridad por tipo y A
   completa. Documentar cómo se conoce la condición individual al decidir.
5. Revisar si quedan ULs del tipo requerido en RDC después de despachar camiones
   mientras hay pedidos lavados atrasados. Retomar C solo con un problema de
   retorno identificado y una hipótesis sobre el dato individual que aporta valor.

D queda como comparación de coordinación entre nodos; B/B2 permanecen en pausa.
La combinación A+D no se elige solo por acortar ciclos: debe evaluarse junto con
backorders y turnover, como explica el PDF.

## Tasks 2 y 3

Comparar baseline y la política elegida con más réplicas y reportar la
variabilidad de las diferencias. Cada réplica, no cada día, es una unidad
experimental. Conservar configuración, código, versiones y entradas externas.

Para ANOVA, elegir al menos tres KPIs y justificar factores y niveles. Demanda
y capacidad de screening son candidatos. Estudiar cuándo cambia el valor de
la trazabilidad y distinguir significancia estadística de relevancia operativa.

## Consigna y entregables

La referencia original es el [Problem description](https://drive.google.com/file/d/1QjMdU0VwPYSbuBlQMbN28AbJmM126r5s/view),
slides 38–41: diagnóstico y políticas con información individual (Task 1),
comparación baseline/traceability (Task 2), análisis experimental con ANOVA
sobre al menos tres medidas (Task 3).

El registro previo de la consigna indica presentación de 15–20 slides sin title
ni agenda, script Python y Excel si es necesario, en ZIP `Group_XX` en WeBeep.
Confirmar allí la fecha de entrega vigente; esta branch no fija un deadline.
