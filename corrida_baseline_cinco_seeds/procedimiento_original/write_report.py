"""Write a narrative report using audited baseline outputs."""
from pathlib import Path
import json
import pandas as pd

p=Path(__file__).resolve().parent
r=pd.read_csv(p/'replications.csv')
a=json.loads((p/'diagnosis.json').read_text())
m=json.loads((p/'batch_metadata.json').read_text())
pool=pd.read_csv(p/'pool_type_summary.csv')
pro=pd.read_csv(p/'producer_type_summary.csv')
daily=pd.read_csv(p/'pool_type_days.csv')
stock=pd.read_csv(p/'network_inventory.csv')
orders=pd.read_csv(p/'orders_by_type.csv')

def fmt(value, digits=2):
    return f'{value:,.{digits}f}'.replace(',', 'X').replace('.', ',').replace('X', '.')

def table(headers, rows):
    return '\n'.join(['| '+' | '.join(headers)+' |', '| '+' | '.join(['---']*len(headers))+' |']+
                     ['| '+' | '.join(map(str,row))+' |' for row in rows])

summary=table(['Seed','Backorders POOL → PRO [RTI]','Backorders PRO → RDC [RTI]','Stock cero [%]','Turnover','Ciclo [días]'],
              [[int(x.seed),fmt(x.pool_backorders),fmt(x.producer_backorders),fmt(x.zero_stock_pct,3),fmt(x.turnover,3),fmt(x.cycle_days)] for x in r.itertuples()]+
              [['Media de réplicas',fmt(r.pool_backorders.mean()),fmt(r.producer_backorders.mean()),fmt(r.zero_stock_pct.mean(),3),fmt(r.turnover.mean(),3),fmt(r.cycle_days.mean())]])
ptype=pool.groupby('crate_type').mean(numeric_only=True)
types=table(['Tipo','Stock lavado medio','Stock sin lavar medio','Backorders lavados medios','Días con atraso / 1.825'],
            [[ct,fmt(x.mean_washed,0),fmt(x.mean_unwashed,0),fmt(x.mean_washed_backorders),int(pool[pool.crate_type==ct].days_washed_backorders.sum())] for ct,x in ptype.iterrows()])
pro_by=pro.groupby(['producer','crate_type']).agg(mean_backorders=('mean_backorders','mean'),zero_days=('zero_days','sum'),days_backorders=('days_backorders','sum'))
affected=pro_by[pro_by.mean_backorders>0].sort_values('mean_backorders',ascending=False)
protable=table(['Productor','Tipo','Backorders medios [RTI]','Observaciones de stock cero'],
               [[producer,ct,fmt(x.mean_backorders),int(x.zero_days)] for (producer,ct),x in affected.iterrows()])
stock_mean=stock.groupby('warehouse')['mean'].mean()
network={'Pooler':stock_mean[stock_mean.index.str.startswith('POOL_')].sum(),
         'Productores':stock_mean[stock_mean.index.str.startswith('PRO_')].sum(),
         'RDC (retorno)':stock_mean['RDC_REVERSE'],
         'RPOS (exhibición + vacíos)':stock_mean['RPOS_DISPLAY']+stock_mean['RPOS_REVERSE']}
networktable=table(['Nodo/grupo','Inventario medio [RTI]','% de flota'],[[n,fmt(v,0),fmt(100*v/322800)] for n,v in network.items()])
per=orders.groupby('crate_type').mean(numeric_only=True)
ordertable=table(['Tipo','Lavado recuperado en el año','Lavado despachado','Pedido lavado con vencimiento en el año','Lavado usado para pedidos sin requisito de lavado'],
                 [[ct,fmt(x.washed_recovered,0),fmt(x.washed_dispatched,0),fmt(x.washed_required_due,0),fmt(x.washed_used_for_unwashed_orders,0)] for ct,x in per.iterrows()])
worst=r.loc[r.producer_backorders.idxmax()]
share4=100*a['shortage_types']['TYPE_4']/r.pool_backorders.mean()
share_pro4=100*pro_by.xs('TYPE_4',level='crate_type').mean_backorders.sum()/r.producer_backorders.mean()
problem_seeds=r.loc[r.pool_backorders>0,'seed'].astype(int).tolist()
runlist='\n'.join(f'- Seed {int(x.seed)}: [{Path(x.result_directory).name}](seed_{int(x.seed)}/{Path(x.result_directory).name}/kpis.json).' for x in r.itertuples())
report=f'''# Diagnóstico del baseline actual: demanda media 7.000

Fecha: 14 de diciembre de 2026. Código: `{m['git_commit']}`.
Se ejecutaron cinco réplicas independientes de 365 días, seeds 101–105, con
la configuración actual del repo: demanda media 7.000, desviación 1.000,
screening 20 UL/día y flota inicial de 322.800 RTIs. No se modificaron políticas,
capacidades ni stocks iniciales. Se incluyen todos los cierres 1–365, sin warm-up.

## Conclusión del lote

El problema observado se concentra en la **disponibilidad de cajas lavadas del
tipo requerido en el Pooler**, con predominio de **TYPE_4**. Hubo backorders del
Pooler en {len(problem_seeds)} de las cinco réplicas (seeds {', '.join(map(str,problem_seeds))});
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

{summary}

La variabilidad del servicio es alta. En la seed {int(worst.seed)}, el máximo diario
de backorders de productores fue {fmt(worst.producer_peak_backorders,0)} RTIs,
con una racha de {int(worst.producer_longest_backorder_streak)} días con saldo
vencido positivo. Cerró el año con {fmt(worst.producer_final_backorders,0)} RTIs
vencidas pendientes. La media anual no muestra por sí sola esa evolución.

No se calcula cumplimiento en plazo: faltan los registros de entregas por pedido
necesarios para ese sexto indicador. El tiempo de ciclo incluye solamente ciclos
completados; un ciclo más corto no implica automáticamente mejor servicio.

## Dónde aparece el faltante

El {fmt(100*a['fraction_washed_backorders_in_pool'],0)} % del backlog del Pooler
correspondió a pedidos que requieren lavado. TYPE_4 explica el {fmt(share4,1)} %
de sus RTI-días de atraso. No se observaron backorders del Pooler para pedidos
sin requisito de lavado. En la seed 104 predominaron TYPE_1 y TYPE_3,
por lo que el diagnóstico no justifica fijar una prioridad permanente a TYPE_4:
el tipo crítico puede cambiar entre réplicas.

{types}

Se observaron {a['washed_backorder_type_days']} combinaciones seed–día–tipo con
backorders que requerían lavado. En el {fmt(100*a['fraction_shortage_type_days_with_unwashed'],0)} %
de ellas había stock **sin lavar del mismo tipo**, y en el
{fmt(100*a['fraction_shortage_type_days_with_other_washed'],0)} % había stock
**lavado de otros tipos**. Las medias condicionales fueron
{fmt(a['mean_unwashed_same_type_on_shortage_days'],0)} y
{fmt(a['mean_other_washed_on_shortage_days'],0)} RTIs, respectivamente.

Esto muestra un desajuste entre tipo y condición de la disponibilidad: sumar todo
el inventario del Pooler oculta el faltante. El stock sin lavar incluye ULs que
hicieron bypass del screening; su acumulación **no es una cola de tratamiento**.
Tampoco puede sustituir una entrega que exige lavado según las reglas actuales.

Los atrasos a RDC se concentran a su vez en los pares con TYPE_4
({fmt(share_pro4,1)} % de los RTI-días de backlog de productores):

{protable}

El stock cero total fue {a['total_zero_stock_observations']} sobre
{a['denominator_stockout']} observaciones compatibles productor–tipo–día.
Backorders y stock cero son distintos: el Pooler entrega después de que los
productores intentan cumplir pedidos, por lo que puede quedar saldo vencido y
stock positivo al mismo cierre. La coincidencia por tipo es evidencia de una
restricción compartida; los reporters agregados no trazan cada pedido atrasado
a una entrega concreta del Pooler.

## Recuperación y disponibilidad

El screening utilizó en promedio el {fmt(a['screening_capacity_use_pct'])} % de
los slots nominales durante el año. En este baseline se procesa solo lo que se
selecciona del retorno entrante; los camiones llegan en múltiplos de 33 UL,
frente a una capacidad de selección de 20 UL. Por eso se llenan los 20 slots en
los días con retorno y quedan sin usar en los días sin retorno. No hay una cola
de recuperación que llene esos días automáticamente.

Con lead time de procesamiento de un día, el buffer del cierre anterior permite
reconstruir cuántas RTIs pasan a stock lavado hoy. El balance se verificó contra
los stocks diarios. Estas son medias de cantidades anuales entre las cinco seeds:

{ordertable}

La última columna representa stock lavado consumido como alternativa para
pedidos sin requisito de lavado. Se obtiene del balance físico menos las
unidades entregadas a pedidos que sí lo exigían, considerando el backlog final.
Sirve para estudiar la asignación de ese recurso; su existencia no demuestra
que reservarlo mejore el servicio total, porque podría trasladar atrasos a otros
pedidos.

## Inventario y retorno

{networktable}

Durante los faltantes lavados, quedó inventario del mismo tipo en RDC en el
{fmt(100*a['fraction_shortage_type_days_with_rdc_remainder'],1)} % de las
observaciones, con media condicional de
{fmt(a['mean_rdc_remainder_on_shortage_days'],0)} RTIs. El total retenido en RDC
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
baseline. Los scripts locales `run_batch.py`, `analyze.py`, `plot.py` y
`write_report.py` documentan el procedimiento empleado para este lote.

## Evidencia

- [KPIs y evolución por réplica](replications.csv).
- [Stock y backorders diarios del Pooler por tipo](pool_type_days.csv).
- [Stock y backorders diarios por productor–tipo](producer_type_days.csv).
- [Resumen por tipo del Pooler](pool_type_summary.csv).
- [Resumen por productor–tipo](producer_type_summary.csv).
- [Inventario por grupo](network_inventory.csv).
- [Pedidos y balance de lavado por tipo](orders_by_type.csv).

{runlist}

![Diagnóstico del baseline](diagnostic.png)
'''
(p/'report.md').write_text(report)
print(p/'report.md')
