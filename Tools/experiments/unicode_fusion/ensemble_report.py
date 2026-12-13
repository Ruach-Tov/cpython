"""Validate every measurement against the same byte oracle before aggregation."""
import csv
from pathlib import Path
from statistics import median
import sys


def read(filename):
    with filename.open() as f:
        return list(csv.DictReader(f))


def gather(root, group):
    ref = {}
    for mode in ['life', 'peak', 'memory', *range(1, 6)]:
        seen = set()
        rows = read(root / f'{group}-{mode}.csv')
        rounds = range(5) if isinstance(mode, int) else range(1)
        for row in rows:
            name, turn = row['case'], int(row['round'])
            key = (name, turn)
            if key in seen or turn not in rounds:
                raise ValueError((group, mode, key))
            seen.add(key)
            signature = (int(row['n']), int(row['output_bytes']), row['sha256'])
            if mode == 'life':
                ref[name] = dict(signature=signature, times=[])
            case = ref[name]
            if signature != case['signature']:
                raise ValueError(f'output mismatch {group} {mode} {key}')
            if mode in ('life', 'peak', 'memory'):
                case.update(row)
        if not ref or seen != {(k, i) for k in ref for i in rounds}:
            raise ValueError(f'incomplete {group} {mode}')
        if isinstance(mode, int):
            for name, case in ref.items():
                case['times'].append(median(int(r['cpu_ns'])/int(r['n'])
                                            for r in rows if r['case'] == name))
    return ref


def summary(root, group):
    data = gather(root, group)
    metrics = ['requests', 'requested_bytes', 'published', 'payload',
               'compose_only', 'compose_bytes', 'edge_bytes', 'unresolved']
    with (root / f'{group}-summary.csv').open('w') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(['case', 'bytes', 'cpu_ns', 'low_ns', 'high_ns', 'peak',
                      'peak_less_result', *metrics, 'batch_pin_peak', 'sha256'])
        for name, row in data.items():
            n, size, digest = row['signature']
            times = row['times']
            partial = int(row['published']) == 0
            out.writerow([name, round(size/n, 2), round(median(times), 2),
                          round(min(times), 2), round(max(times), 2),
                          row['peak'], row['peak_less_result'],
                          *[round(int(row[k])/n, 3) if not partial or k in metrics[:2]
                            else '' for k in metrics],
                          '' if partial else row['pin_peak'], digest])


def history(root):
    trials = []
    for i in range(1, 6):
        rows = read(root / f'history-{i}.csv')
        trial = {(r['case'], r['method'], int(r['round'])): r for r in rows}
        if len(trial) != len(rows) or (trials and trial.keys() != trials[0].keys()):
            raise ValueError(i)
        trials.append(trial)
    with (root / 'history-summary.csv').open('w') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(['case', 'method', 'stock_ns', 'prior_ns', 'speedup',
                      'low', 'high', 'stock_peak', 'prior_peak'])
        for name, method, turn in trials[0]:
            if method == 'stock' or turn:
                continue
            stock, prior, ratios, old_peak, new_peak = [], [], [], [], []
            for trial in trials:
                a = [float(trial[name, 'stock', j]['ns']) for j in range(9)]
                b = [float(trial[name, method, j]['ns']) for j in range(9)]
                stock.append(median(a))
                prior.append(median(b))
                ratios.append(median(x/y for x, y in zip(a, b)))
                old_peak.append(int(trial[name, 'stock', 0]['peak']))
                new_peak.append(int(trial[name, method, 0]['peak']))
            out.writerow([name, method, median(stock), median(prior),
                          *[round(fn(ratios), 3) for fn in (median, min, max)],
                          median(old_peak), median(new_peak)])


if __name__ == '__main__':
    root = Path(sys.argv[1])
    for group in ('dev', 'holdout'):
        summary(root, group)
    if (root / 'history-1.csv').exists():
        history(root)
