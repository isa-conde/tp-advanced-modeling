# KPIs finales del baseline

La referencia acordada es [Notas TP - SdS](<docs/Notas TP - SdS.pdf>), sección
«KPIs actuales y cambio propuesto» (página 1). Esta definición reemplaza el
segundo borrador de noviembre. La implementación de referencia es la de Luana
en `Assignment_code_baseline_corrected.py`.

## Reglas comunes

- Calcular cada réplica por separado, normalmente durante 365 días.
- Observar al cierre de toda la secuencia diaria, incluida la entrega POOL → PRO.
- Excluir el estado inicial del día 0 de los promedios y frecuencias.
- Usar las mismas definiciones y horizonte para comparar escenarios.
- Los contadores de medición no intervienen en las decisiones operativas.

| KPI | Definición | Unidad e interpretación |
| --- | --- | --- |
| Inventario promedio | Media de RTIs físicos al cierre, por nodo, tipo y estado cuando corresponda. En el Pooler, distinguir lavado, sin lavar y buffer de procesamiento. | RTIs. Interpretar acumulación junto con disponibilidad y backorders. |
| Backorders promedio | Media de los saldos vencidos y pendientes al cierre. Un saldo persistente vuelve a contar cada día. Separar POOL → productores de productores → RDC. | RTIs por tier; no sumar ambos como si fueran un único compromiso. |
| Frecuencia de stock cero | 100 × observaciones con stock vacío / observaciones productor–tipo compatible–día. | %. Un par vacío puede haber cumplido todos sus pedidos. |
| Turnover de RTIs | Ciclos de reúso observados completados / flota inicial completa. | Ciclos por RTI durante el horizonte, sin anualizar corridas cortas. |
| Tiempo medio de ciclo | Media de los días entre dos despachos consecutivos del mismo RTI desde un productor al RDC. | Días por ciclo completado. Interpretar junto con turnover. |

## Inventario y backorders

Cada caja cuenta una sola vez en el inventario físico. Los estados son partes
del total, no cantidades adicionales. `on_order_from_pool` representa pedidos,
no inventario físico. Los traslados del baseline son síncronos y no dejan stock
en tránsito al cierre.

La exportación de Luana usa los grupos de stock existentes: `POOL_WASHED`,
`POOL_UNWASHED`, `POOL_BUFFER`, cada `PRO_*`, `RDC_REVERSE`, `RPOS_DISPLAY` y
`RPOS_REVERSE`, desglosados por tipo. Los RPOS están agregados entre los 20
puntos de venta; no se dispone de su desglose individual en estas tablas.
Los estados del Pooler y RPOS deben sumarse para obtener sus totales.

Un pedido está vencido cuando `día >= creation_step + lead_time`. Se usa el
saldo operativo de `order_book`, no la cantidad original de `all_orders`.
Los pedidos al Pooler se convierten de UL a RTIs multiplicando por `UL_SIZE`.
Los ceros diarios forman parte de ambos promedios de backorders.

## Ciclos observados

El primer despacho PRO → RDC de una RTI inicia la observación. El siguiente
completa un ciclo y registra la diferencia de días; cada despacho posterior
completa otro. No se supone un despacho previo para cajas que comienzan en RDC
o RPOS. Los ciclos abiertos al final del horizonte quedan fuera del promedio
de duración. Por eso un tiempo menor, por sí solo, no demuestra más circulación.

La flota inicial incluye las cajas que nunca salen o nunca completan un ciclo.
Sin ciclos completados, el turnover es cero para una flota no vacía y el tiempo
medio es N/A (`null` en JSON y celda vacía en Excel). Con flota vacía, el turnover
también es N/A. Sin días observados, se rechaza el cálculo.

## Sexto indicador propuesto

El PDF propone, como pendiente, el porcentaje de RTIs entregados al RDC en plazo
sobre las unidades pedidas con vencimiento dentro del año. Todavía no forma
parte de los cinco KPIs implementados. Adoptarlo requiere registrar cantidad
y momento de cada entrega, incluidas las entregas parciales.

La ejecución y los archivos de salida se explican en
[MEDICIONES_KPIS.md](MEDICIONES_KPIS.md).
