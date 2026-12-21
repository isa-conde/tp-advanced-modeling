"""Audit and diagnose the current baseline from existing run outputs; no model edits."""
from pathlib import Path
import hashlib
import json
import math
import sys

import pandas as pd
import openpyxl

batch = Path(__file__).resolve().parent
summary_keys = {
    'pool_backorders': 'Average Backorders - POOL to Producers [RTI]',
    'producer_backorders': 'Average Backorders - Producers to RDC [RTI]',
    'zero_stock_pct': 'Zero-Stock Frequency [%]',
    'turnover': 'RTI Turnover [completed cycles / initial RTI]',
    'cycle_days': 'Average Cycle Time [days / completed cycle]',
    'cycles': 'Completed Observed Cycles',
    'fleet': 'Initial RTI Fleet',
}
manifest = json.loads((batch / 'batch_metadata.json').read_text())

def close(a, b):
    assert math.isclose(float(a), float(b), rel_tol=1e-10, abs_tol=1e-8), (a, b)

def longest(mask):
    best = current = 0
    for flag in mask:
        current = current + 1 if flag else 0
        best = max(best, current)
    return best

replications, pool_days, producer_days, stock_rows, order_rows, audits = [], [], [], [], [], []
reference_config = reference_hashes = None
for seed in manifest['seeds']:
    paths = list((batch / f'seed_{seed}').glob('*/kpis.json'))
    assert len(paths) == 1, (seed, paths)
    directory = paths[0].parent
    result = json.loads(paths[0].read_text())
    metadata, kpis = result['metadata'], result['kpis']
    cfg = metadata['configuration']
    assert metadata['seed'] == seed and metadata['horizon_days'] == 365
    assert cfg['RDC_DAILY_DEMAND_MEAN'] == 7000 and cfg['POOL_PROCESSING_TIME'] == 1
    if reference_config is None:
        reference_config, reference_hashes = cfg, metadata['source_sha256']
    assert cfg == reference_config and metadata['source_sha256'] == reference_hashes
    for name, sha in reference_hashes.items():
        assert hashlib.sha256((batch.parents[1] / name).read_bytes()).hexdigest() == sha
    raw = pd.read_csv(directory / 'daily_records.csv')
    assert raw.Step.tolist() == list(range(366))
    assert raw.isna().sum().sum() == 0
    assert (raw.select_dtypes(include='number') >= 0).all().all()
    stocks = raw.filter(regex=r'^Stock\|')
    assert (stocks.sum(axis=1) == 322800).all()
    assert (raw.filter(regex=r'^Stock\|RDC_REVERSE\|').iloc[1:].sum(axis=1) < 6600).all()
    for ct, total in [('TYPE_1', 78200), ('TYPE_2', 78200), ('TYPE_3', 88200), ('TYPE_4', 78200)]:
        assert (stocks.filter(regex=ct + '$').sum(axis=1) == total).all()
    daily = raw[raw.Step > 0].set_index('Step')
    pool_bo = daily.filter(regex=r'^Backorders\|POOL_').sum(axis=1)
    pro_bo = daily.filter(regex=r'^Backorders\|PRO_').sum(axis=1)
    close(pool_bo.mean(), kpis[summary_keys['pool_backorders']])
    close(pro_bo.mean(), kpis[summary_keys['producer_backorders']])
    for row in result['average_inventory']:
        close(daily[f"Stock|{row['Warehouse']}|{row['Crate Type']}"].mean(), row['Average Inventory [RTI]'])
    zeros = 0
    for row in result['zero_stock_by_producer_type']:
        p, ct = row['Producer'], row['Crate Type']
        available, backlog = daily[f'Stock|{p}|{ct}'], daily[f'Backorders|{p}|{ct}']
        assert int((available == 0).sum()) == row['Zero-Stock Days']
        assert row['Observed Days'] == 365
        zeros += int((available == 0).sum())
        for day in daily.index:
            producer_days.append(dict(seed=seed, day=int(day), producer=p, crate_type=ct,
                                      stock=int(available.loc[day]), backorders=int(backlog.loc[day]),
                                      stockout=int(available.loc[day] == 0)))
    close(100 * zeros / (365 * 13), kpis[summary_keys['zero_stock_pct']])
    close(kpis[summary_keys['cycles']] / kpis[summary_keys['fleet']], kpis[summary_keys['turnover']])
    # Independently match JSON to all three actual Excel KPI tables.
    excel = next(directory.glob('*.xlsx'))
    book = openpyxl.load_workbook(excel, read_only=True, data_only=True)
    for key, value in list(book['KPI_Summary'].values)[1:]:
        close(value, kpis[key])
    for sheet, key in [('KPI_AvgInventory', 'average_inventory'), ('KPI_ZeroStock', 'zero_stock_by_producer_type')]:
        rows = list(book[sheet].values)
        for actual, expected in zip(rows[1:], result[key], strict=True):
            for field, value in zip(rows[0], actual, strict=True):
                if isinstance(value, (float, int)):
                    close(value, expected[field])
                else:
                    assert value == expected[field]
    book.close()
    orders = pd.read_excel(excel, sheet_name='Orders')
    rdc_orders = orders[orders.Issuer == 'RDC_1']
    demand = rdc_orders.groupby('Step').Quantity.sum().reindex(range(1, 366), fill_value=0)
    requested_due = rdc_orders[rdc_orders.Step + rdc_orders['Lead Time'] <= 365].Quantity.sum()
    dispatched = daily.filter(regex=r'^Flow\|PRO_\d+\|RDC\|').sum(axis=1)
    # All PRO fulfillment happens when due; conservation reconciles end-of-year due backlog.
    assert int(requested_due - dispatched.sum()) == int(pro_bo.iloc[-1])
    for ct in cfg['CRATE_TYPE_NAMES']:
        washed = daily[f'Stock|POOL_WASHED|{ct}']
        unwashed = daily[f'Stock|POOL_UNWASHED|{ct}']
        buffer = daily[f'Stock|POOL_BUFFER|{ct}']
        washed_bo = daily[f'Backorders|POOL_WASHED|{ct}']
        unwashed_bo = daily[f'Backorders|POOL_UNWASHED|{ct}']
        other_washed = daily.filter(regex=r'^Stock\|POOL_WASHED\|').sum(axis=1) - washed
        incoming = daily[f'Flow|RDC|POOL|{ct}']
        prior = raw.set_index('Step')[f'Stock|POOL_BUFFER|{ct}'].shift(1).loc[daily.index]
        # With one-day processing, yesterday's buffer is today's recovered stock.
        recovered = prior
        start_washed = raw.set_index('Step')[f'Stock|POOL_WASHED|{ct}'].shift(1).loc[daily.index]
        washed_sent = start_washed + recovered - washed
        assert (washed_sent >= 0).all()
        for day in daily.index:
            pool_days.append(dict(seed=seed, day=int(day), crate_type=ct,
                                  washed=int(washed.loc[day]), unwashed=int(unwashed.loc[day]),
                                  processing=int(buffer.loc[day]), washed_backorders=int(washed_bo.loc[day]),
                                  unwashed_backorders=int(unwashed_bo.loc[day]),
                                  other_types_washed=int(other_washed.loc[day]),
                                  rdc_remaining=int(daily.loc[day, f'Stock|RDC_REVERSE|{ct}']),
                                  returned_to_pool=int(incoming.loc[day]),
                                  recovered_today=int(recovered.loc[day]), washed_sent=int(washed_sent.loc[day])))
        pool_orders = orders[(orders.Supplier == 'POOL_1') & (orders['Crate Type'] == ct)]
        washed_orders = pool_orders[pool_orders['Needs Wash'] == True]
        order_rows.append(dict(seed=seed, crate_type=ct,
                               rdc_requested=int(rdc_orders[rdc_orders['Crate Type'] == ct].Quantity.sum()),
                               pool_requested=int(pool_orders.Quantity.sum() * cfg['UL_SIZE']),
                               pool_washed_requested=int(washed_orders.Quantity.sum() * cfg['UL_SIZE']),
                               washed_required_due=int(washed_orders.loc[washed_orders.Step + washed_orders['Lead Time'] <= 365, 'Quantity'].sum() * cfg['UL_SIZE']),
                               washed_required_fulfilled=int(washed_orders.loc[washed_orders.Step + washed_orders['Lead Time'] <= 365, 'Quantity'].sum() * cfg['UL_SIZE'] - washed_bo.iloc[-1]),
                               washed_used_for_unwashed_orders=int(washed_sent.sum() - (washed_orders.loc[washed_orders.Step + washed_orders['Lead Time'] <= 365, 'Quantity'].sum() * cfg['UL_SIZE'] - washed_bo.iloc[-1])),
                               washed_recovered=int(recovered.sum()), washed_dispatched=int(washed_sent.sum())))
    for warehouse in sorted({c.split('|')[1] for c in stocks.columns}):
        values = daily.filter(regex=r'^Stock\|' + warehouse + r'\|').sum(axis=1)
        stock_rows.append(dict(seed=seed, warehouse=warehouse, mean=float(values.mean()),
                               initial=int(raw.filter(regex=r'^Stock\|' + warehouse + r'\|').iloc[0].sum()),
                               final=int(values.iloc[-1]), minimum=int(values.min()), maximum=int(values.max())))
    total_buffer = daily.filter(regex=r'^Stock\|POOL_BUFFER\|').sum(axis=1)
    returns = daily.filter(regex=r'^Flow\|RDC\|POOL\|').sum(axis=1)
    cap = cfg['POOL_SCREENING_CAPACITY'] * cfg['UL_SIZE']
    assert (total_buffer == returns.clip(upper=cap)).all()
    record = dict(seed=seed, **{alias: kpis[label] for alias, label in summary_keys.items()},
                  pool_days_with_backorders=int((pool_bo > 0).sum()), pool_peak_backorders=int(pool_bo.max()),
                  pool_longest_backorder_streak=longest(pool_bo > 0), pool_final_backorders=int(pool_bo.iloc[-1]),
                  producer_days_with_backorders=int((pro_bo > 0).sum()), producer_peak_backorders=int(pro_bo.max()),
                  producer_longest_backorder_streak=longest(pro_bo > 0), producer_final_backorders=int(pro_bo.iloc[-1]),
                  zero_observations=zeros, demand_mean_realized=float(demand.mean()),
                  total_demand=int(demand.sum()), total_dispatched=int(dispatched.sum()),
                  screening_capacity_use_pct=float(100 * total_buffer.mean() / cap),
                  screening_full_days=int((total_buffer == cap).sum()),
                  pool_backorders_last30=float(pool_bo.tail(30).mean()), producer_backorders_last30=float(pro_bo.tail(30).mean()),
                  result_directory=str(directory))
    replications.append(record)
    audits.append(dict(seed=seed, status='PASS', days=365, conservation_by_type=True,
                       excel_json_match=True, csv_reconciliation=True, due_demand_balance=True))

reps = pd.DataFrame(replications)
pool = pd.DataFrame(pool_days)
pros = pd.DataFrame(producer_days)
stock = pd.DataFrame(stock_rows)
orders = pd.DataFrame(order_rows)
assert (orders.washed_used_for_unwashed_orders >= 0).all()
for name, frame in [('replications', reps), ('pool_type_days', pool), ('producer_type_days', pros),
                    ('network_inventory', stock), ('orders_by_type', orders)]:
    frame.to_csv(batch / f'{name}.csv', index=False)
pool_summary = pool.groupby(['seed', 'crate_type']).agg(
    mean_washed=('washed','mean'), mean_unwashed=('unwashed','mean'), mean_processing=('processing','mean'),
    mean_washed_backorders=('washed_backorders','mean'), mean_unwashed_backorders=('unwashed_backorders','mean'),
    peak_washed_backorders=('washed_backorders','max'),
    days_washed_backorders=('washed_backorders',lambda x:int((x>0).sum())),
    days_without_washed=('washed',lambda x:int((x==0).sum())),
    final_washed=('washed','last'), final_unwashed=('unwashed','last')).reset_index()
pool_summary.to_csv(batch / 'pool_type_summary.csv',index=False)
pro_summary = pros.groupby(['seed','producer','crate_type']).agg(
    mean_stock=('stock','mean'), mean_backorders=('backorders','mean'), peak_backorders=('backorders','max'),
    days_backorders=('backorders',lambda x:int((x>0).sum())), zero_days=('stockout','sum')).reset_index()
pro_summary.to_csv(batch / 'producer_type_summary.csv',index=False)

exposure = pool[pool.washed_backorders > 0]
aggregate = dict(
    replications=5, seeds=manifest['seeds'], horizon_days=365, demand_mean=7000,
    metrics={key:dict(mean=float(reps[key].mean()), minimum=float(reps[key].min()),maximum=float(reps[key].max()),
                      sample_sd=float(reps[key].std(ddof=1))) for key in summary_keys if key not in ('fleet','cycles')},
    washed_backorder_type_days=len(exposure),
    fraction_washed_backorders_in_pool=float(pool.washed_backorders.sum() / (pool.washed_backorders.sum()+pool.unwashed_backorders.sum())),
    fraction_shortage_type_days_with_unwashed=float((exposure.unwashed>0).mean()) if len(exposure) else None,
    fraction_shortage_type_days_with_other_washed=float((exposure.other_types_washed>0).mean()) if len(exposure) else None,
    mean_unwashed_same_type_on_shortage_days=float(exposure.unwashed.mean()) if len(exposure) else None,
    mean_other_washed_on_shortage_days=float(exposure.other_types_washed.mean()) if len(exposure) else None,
    fraction_shortage_type_days_with_rdc_remainder=float((exposure.rdc_remaining>0).mean()) if len(exposure) else None,
    mean_rdc_remainder_on_shortage_days=float(exposure.rdc_remaining.mean()) if len(exposure) else None,
    shortage_types=pool.groupby('crate_type').washed_backorders.mean().to_dict(),
    screening_capacity_use_pct=float(reps.screening_capacity_use_pct.mean()),
    total_zero_stock_observations=int(reps.zero_observations.sum()),
    denominator_stockout=5*365*13,
)
(batch / 'diagnosis.json').write_text(json.dumps(aggregate,indent=2,allow_nan=False)+'\n')
(batch / 'audit.json').write_text(json.dumps(audits,indent=2)+'\n')


print(reps.drop(columns=['result_directory']).to_string(index=False))
print('\nAGGREGATE\n'+json.dumps(aggregate,indent=2))
print('\nPOOL\n'+pool_summary.groupby('crate_type').mean(numeric_only=True).to_string())
print('\nPRODUCERS\n'+pro_summary.groupby(['producer','crate_type']).mean(numeric_only=True).to_string())
print('\nINVENTORY\n'+stock.groupby('warehouse').mean(numeric_only=True).to_string())
print('\nORDERS\n'+orders.groupby('crate_type').mean(numeric_only=True).to_string())
