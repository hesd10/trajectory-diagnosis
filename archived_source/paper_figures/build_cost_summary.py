"""Derive recorded per-method costs from the frozen unique-Thread ledger."""
from pathlib import Path
from collections import defaultdict
import json

HERE = Path(__file__).resolve().parent
ledger = json.loads((HERE / 'DIAGNOSIS_COST_UNIQUE_THREADS.json').read_text())
threads = ledger['threads']
assert len({x['thread'] for x in threads}) == len(threads)
assert sum(x['total_tokens'] for x in threads) == ledger['known_total_tokens']
groups = defaultdict(lambda: dict(threads=0, total_tokens=0, cached_input_tokens=0))
for row in threads:
    g = groups[row['stage']]
    g['threads'] += 1
    for key in ['total_tokens', 'cached_input_tokens']:
        g[key] += row[key]
for g in groups.values():
    g['mean_recorded_tokens_per_execution'] = g['total_tokens'] / 193
    g['mean_cached_input_tokens_per_execution'] = g['cached_input_tokens'] / 193
result = dict(evaluated_executions=193, recorded_total_tokens=ledger['known_total_tokens'],
              overall_recorded_tokens_per_execution=ledger['known_total_tokens']/193,
              stages=dict(groups),
              note='Recorded usage only. Missing receipts remain unknown. Cached input is included in total. No monetary-cost or latency estimate.')
(HERE / 'recorded_cost_summary.json').write_text(json.dumps(result, indent=2) + '\n')
tex = r'''\begin{table}[htbp]
\centering\small
\caption{Recorded diagnosis cost per evaluated trajectory. Each row includes all stages of that method and excludes reference construction and review. Cached input is already included in the total. Values are in millions of tokens, averaged over 193 trajectories.}
\label{tab:cost}
\begin{tabular}{lrr}\toprule
Method & Mean recorded total & Cached input within total\\\midrule
'''
for key, name in [('direct','Direct'),('reflect','REFLECT-adapted'),('v1_fixed','Earlier V1 fixed'),('v21_fixed','Ours (V2.1 fixed, L1--L4)')]:
    g = groups[key]
    tex += f"{name} & {g['total_tokens']/193/1e6:.3f} & {g['cached_input_tokens']/193/1e6:.3f}" + r'\\' + '\n'
tex += r'''\bottomrule
\end{tabular}
\end{table}
'''
target = HERE.parent.parent / 'figures/cost193.tex'
target.write_text(tex)
print(json.dumps(result, indent=2))
