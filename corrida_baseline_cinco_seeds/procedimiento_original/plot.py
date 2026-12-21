"""Plot the audited diagnostic CSVs; requires matplotlib (optional for analysis)."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
batch=Path(__file__).resolve().parent
pool=pd.read_csv(batch/'pool_type_days.csv')
pros=pd.read_csv(batch/'producer_type_days.csv')
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
fig, axes = plt.subplots(2,2,figsize=(13,9),layout='constrained')
fig.suptitle('Baseline actual · demanda media 7.000 · 5 réplicas de 365 días',fontsize=15)
for seed, group in pool.groupby('seed'):
    series=group.groupby('day').washed_backorders.sum()
    axes[0,0].plot(series.index,series.values,label=str(seed),linewidth=1)
axes[0,0].set(title='Backorders del Pooler que requieren lavado',xlabel='Día',ylabel='RTIs vencidas pendientes')
axes[0,0].legend(title='Seed',ncol=3,fontsize=8)
state=pool.groupby('crate_type')[['washed','unwashed','processing']].mean()
bottom=np.zeros(len(state))
for col,color,label in [('washed','#287d8e','Lavado'),('unwashed','#9ca3af','Sin lavar / bypass'),('processing','#df9c38','Procesamiento')]:
    axes[0,1].bar(state.index,state[col],bottom=bottom,color=color,label=label)
    bottom+=state[col].values
axes[0,1].set(title='Inventario medio del Pooler por tipo',ylabel='RTIs')
axes[0,1].legend(fontsize=8)
bo=pool.groupby('crate_type')[['washed_backorders','unwashed_backorders']].mean()
axes[1,0].bar(bo.index,bo.washed_backorders,color='#287d8e',label='Requiere lavado')
axes[1,0].bar(bo.index,bo.unwashed_backorders,bottom=bo.washed_backorders,color='#9ca3af',label='No requiere lavado')
axes[1,0].set(title='Backorders medios del Pooler por tipo',ylabel='RTIs')
axes[1,0].legend(fontsize=8)
pro=pros.groupby('producer').agg(mean_backorders=('backorders','sum'),zero_days=('stockout','sum'))
pro.mean_backorders/=5*365
axes[1,1].bar(pro.index,pro.mean_backorders,color='#bb5656')
axes[1,1].set(title='Backorders medios de productores al RDC',ylabel='RTIs',xlabel='Productor')
for ax in axes.flat:
    ax.spines[['top','right']].set_visible(False)
    ax.grid(axis='y',alpha=.15)
fig.savefig(batch / 'diagnostic.png',dpi=180)
plt.close(fig)
