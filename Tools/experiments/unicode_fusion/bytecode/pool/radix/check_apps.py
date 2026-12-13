"""Replay the non-JSON application suite without enabling interpreter monitoring."""
import csv
from pathlib import Path
import sys

lab = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(lab))
from measure import digest
from ensemble import development, holdouts

for label, suite in [('dev', development), ('holdout', holdouts)]:
    with (lab.parent / 'data_ensemble' / (label + '-life.csv')).open() as fp:
        expected = {r['case']: r['sha256'] for r in csv.DictReader(fp)
                    if not r['case'].startswith('json_')}
    seen = []
    for name, n, fn in suite():
        if name.startswith('json_'):
            break
        if digest([fn(i) for i in range(n)]) != expected[name]:
            raise ValueError(name)
        seen.append(name)
    if seen != list(expected):
        raise ValueError(seen)
    print(label, len(seen))
