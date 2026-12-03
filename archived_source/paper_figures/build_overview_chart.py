"""Rebuild the Figure 1 chart from the frozen, unrounded task-equal scores."""
from pathlib import Path
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
rows = list(csv.DictReader((HERE/'all_three_main_and_strata.csv').open(encoding='utf-8-sig')))
data = {r['method']:r for r in rows if r['group']=='ALL' and r['stratum']=='ALL'}
methods = ['direct', 'reflect', 'v21_fixed_post']
names = ['Direct', 'REFLECT-adapted', 'Ours']
colors = ['#738393', '#C9904A', '#087F83']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False})
fig, axes = plt.subplots(1,2,figsize=(10.3,3.15))
for ax, metric in zip(axes, ['MAIN','LOCAL']):
    values = [100*float(data[m][metric+'_Task_equal']) for m in methods]
    delta = values[2] - values[0]
    ax.barh([2,1,0], values, color=colors, height=.54, zorder=3)
    ax.set_yticks([2,1,0], names)
    ax.tick_params(axis='y', length=0, pad=7)
    ax.set_xlim(0,100)
    ax.set_xticks([0,25,50,75,100])
    ax.set_xlabel('FULL coverage (%)', labelpad=6)
    ax.grid(axis='x', color='#E5E9EC', zorder=0)
    ax.set_ylim(-.65,2.65)
    ax.set_title(metric, loc='left', fontsize=13, fontweight='bold', pad=31)
    ax.text(0,1.04,f'+{delta:.2f} pp vs Direct',transform=ax.transAxes,color='#087F83',fontsize=10.8,fontweight='bold')
    for y, val in zip([2,1,0], values):
        ax.text(val-2, y, f'{val:.2f}', ha='right',va='center', color='white',fontsize=10.5,fontweight='bold')
fig.subplots_adjust(left=.15,right=.975,top=.76,bottom=.20,wspace=.60)
fig.savefig(HERE.parent.parent/'figures/overview193_chart.pdf',metadata={'Title':'Formal diagnosis coverage on 193 failures','Creator':'build_overview_chart.py'})
plt.close(fig)
