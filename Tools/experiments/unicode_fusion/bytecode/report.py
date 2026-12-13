"""Check all transcripts and summarize paired CPU ratios independently."""
import csv
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
base = Path(__file__).resolve().parents[1] / 'data_ensemble' / 'dev-life.csv'
with base.open() as fp:
    oracle = {r['case']: r['sha256'] for r in csv.DictReader(fp)}
short = {'strings', 'one', 'default', 'float'}
focused = short | {'integer', 'prompt', 'tqdm'}


def load(label, rounds=1, sparse=False):
    values = {}
    with (root / (label + '.csv')).open() as fp:
        for r in csv.DictReader(fp):
            k = r['case']
            if k not in oracle and k not in short:
                raise ValueError(k)
            if r['sha256'] != oracle.setdefault(k, r['sha256']):
                raise ValueError((label, k, 'output changed'))
            rows = values.setdefault(k, [])
            if int(r['round']) != len(rows):
                raise ValueError((label, k, 'round'))
            rows.append(r)
    if values.keys() != (focused if sparse else oracle.keys() | short):
        raise ValueError(label)
    if any(len(rows) != rounds for rows in values.values()):
        raise ValueError((label, 'incomplete'))
    return values


def limits(ratios):
    return [round(f(ratios), 3) for f in (median, min, max)]


coverage = load('coverage')
metrics = {label: load(label) for p in ('fork', 'trial')
           for label in (p+'-memory', p+'-peak')}
times = {p: [load(f'{p}-{i}', 5) for i in range(1, 6)] for p in ('fork', 'trial')}
with (root / 'summary.csv').open('w') as fp:
    out = csv.writer(fp, lineterminator='\n')
    out.writerow(['case', 'outputs', 'builds', 'fields', 'fork_ns', 'trial_ns',
                  'speedup', 'low', 'high', 'fork_calls', 'trial_calls',
                  'fork_bytes', 'trial_bytes', 'fork_peak', 'trial_peak'])
    for k, (r,) in coverage.items():
        n = int(r['n'])
        a, b = [[median(float(x['first']) for x in run[k]) for run in runs]
                for runs in times.values()]
        out.writerow([k, n, r['first'], r['second'], round(median(a), 1), round(median(b), 1),
                      *limits([x/y for x, y in zip(a, b)]),
                      *[round(int(metrics[p+'-memory'][k][0][field])/n, 3)
                        for field in ('first', 'second') for p in times],
                      *[metrics[p+'-peak'][k][0]['first'] for p in times]])

pairs = [load(f'pair-{i}', 15, True) for i in range(1, 6)]
with (root / 'focused.csv').open('w') as fp:
    out = csv.writer(fp, lineterminator='\n')
    out.writerow(['case', 'fork_ns', 'trial_ns', 'speedup', 'low', 'high'])
    for k in pairs[0]:
        ratios = [median(float(x['fork_ns'])/float(x['trial_ns']) for x in run[k])
                  for run in pairs]
        out.writerow([k, *[round(median(median(float(x[p]) for x in run[k]) for run in pairs), 1)
                          for p in ('fork_ns', 'trial_ns')], *limits(ratios)])
