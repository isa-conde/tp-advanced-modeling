# Medición de los KPIs finales

La definición vigente está en [kpi.md](kpi.md), basada en
[Notas TP - SdS](<docs/Notas TP - SdS.pdf>). El cálculo único es la implementación
de Luana en `Assignment_code_baseline_corrected.py`: el Excel y el runner
reproducible usan `calculate_kpis()` y generan las mismas tres tablas.

Se retiró el observador del segundo borrador de noviembre, que calculaba un
quinto indicador diferente. El runner ya no conserva una segunda definición de
los KPIs ni exporta su esquema anterior. Los resultados históricos guardados
fuera de Git deben interpretarse con las definiciones y el código de su corrida.

## De los eventos a las tablas

| Registro | Implementación | Salida |
| --- | --- | --- |
| Inventario | Media de reporters `Stock|...` durante todos los días observados, excluyendo 0. | `KPI_AvgInventory`: grupo de stock, tipo y media. |
| Backorders | Media de la suma diaria de reporters `Backorders|POOL_...` y `Backorders|PRO_...`, en RTIs y separados por tier. | Dos filas de `KPI_Summary`. |
| Stock cero | `record_daily_kpis()` cuenta cada par productor–tipo compatible al cierre. | Frecuencia global en `KPI_Summary` y detalle en `KPI_ZeroStock`. |
| Turnover | Cada RTI guarda su último despacho PRO → RDC y el número de ciclos completados; se divide por la flota inicial. | `KPI_Summary`, junto con ciclos y flota. |
| Tiempo de ciclo | Cada segundo despacho y posterior registra días desde el anterior; se promedian todos los ciclos completados. | `KPI_Summary`. |

El inventario sigue la agregación de Luana: productores individuales, tres
estados del Pooler, reverso del RDC y dos estados de los RPOS agregados. No se
exportan inventarios de cada RPOS individual. Las tablas incluyen tipos
incompatibles con inventario cero; la frecuencia de stock cero solo incluye
pares compatibles.

La observación ocurre después de toda la actividad del día, incluida la entrega
POOL → PRO. No mide faltantes intradía. El Excel y `daily_records.csv` incluyen
el estado inicial 0 para auditoría; los KPIs lo excluyen. Todos los indicadores
usan el horizonte efectivamente ejecutado, incluso si supera los 365 días
predeterminados.

## Ejecución directa

```bash
python Assignment_code_baseline_corrected.py
```

Ejecuta 365 días y escribe en `run_corrected_YYYY.MM.DD_HH.MM/` un Excel con
`Stock`, `Flows`, `Backorders`, `Orders`, `KPI_Summary`, `KPI_AvgInventory` y
`KPI_ZeroStock`. No fija seed. El destino tiene precisión de un minuto: evitar
repetir una ejecución dentro del mismo minuto si se desean conservar ambas.

## Réplica reproducible

```bash
python run_kpis.py --seed 42 --days 365 --excel
```

El runner usa la misma configuración y lógica operativa del baseline. Fija
`random.seed` antes de construir el modelo y reinicia el proceso con
`PYTHONHASHSEED=0` si es necesario, porque el baseline itera sobre sets de tipos.
La reproducibilidad requiere el mismo código, configuración y versiones.
Los UUIDs de pedidos y los nombres de carpeta pueden diferir.

Cada corrida crea un destino exclusivo en `results/kpis_final/<run_id>/`.
Puede cambiarse con `--output`. `--excel` es opcional.

| Archivo | Contenido |
| --- | --- |
| `metadata.json` | Seed, horizonte, configuración efectiva, versiones y hashes del código y las definiciones. |
| `kpis.json` | Metadata, filas de `KPI_Summary` como diccionario y las tablas de inventario y stock cero. Su presencia indica que terminó la exportación de KPIs y CSV. |
| `kpi_summary.csv` | La misma tabla que `KPI_Summary` del Excel. |
| `average_inventory.csv` | La misma tabla que `KPI_AvgInventory`. |
| `zero_stock.csv` | La misma tabla que `KPI_ZeroStock`. |
| `daily_records.csv` | Reporters diarios de stock, flujos y backorders, con columna `Step` e incluido el día 0. |
| `sim_log_<run_id>.xlsx` | Solo con `--excel`: registros originales, pedidos y las tres tablas KPI de Luana. |

Los nombres de las filas del resumen conservan las etiquetas de Luana. El
inventario es un perfil tabular, no un único número del resumen. N/A se guarda
como `null` en JSON y celda vacía en Excel/CSV. No se compara una corrida corta
con un año completo como si ambas fueran resultados anuales.

## Comprobaciones

```bash
python -m unittest discover -s tests -v
```

Las pruebas de KPIs verifican con resultados conocidos: exclusión del día 0,
pares compatibles, saldos parciales y futuros, conversión de UL a RTIs,
separación de tiers, inventario medio, primer despacho sin ciclo, segundo
con ciclo y duración, N/A, exportación JSON/CSV y horizontes distintos del
predeterminado. Se conservan las pruebas de estados iniciales y permanencia.

## Corrida de Luana

El [Excel subido por Luana](kpis_baseline/sim_log_2026.12.14_16.01.xlsx) contiene
una corrida de 365 días, con una flota de 322.800 RTIs. Reporta backorders
medios POOL → PRO de 18,0822 RTIs, PRO → RDC de 0, stock cero de 0 %,
2.259.648 ciclos completados, turnover de 7,00015 y tiempo medio de ciclo de
41,77284 días.

Se reconciliaron inventarios, backorders y stock cero con las hojas diarias;
el stock conserva la flota total y por tipo en todos los cierres. El archivo
no registra seed ni metadata suficiente para reproducir exactamente esa
corrida. Es una réplica individual, no las medias exploratorias de tres
réplicas presentadas en el PDF.
