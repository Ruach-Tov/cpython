"""Screen a candidate against a reference without averaging away regressions."""
import csv
from pathlib import Path
import sys


def load(root, suite):
    with (Path(root) / f'{suite}-summary.csv').open() as f:
        rows = list(csv.DictReader(f))
    result = {r['case']: r for r in rows}
    if len(rows) != len(result) or not result:
        raise ValueError('empty or duplicate cases')
    return result


def compare(before, after):
    if before.keys() != after.keys():
        raise ValueError('case set changed')
    for name, a in before.items():
        b = after[name]
        if a['sha256'] != b['sha256']:
            raise ValueError('output mismatch in ' + name)
        if float(b['low_ns']) > float(a['high_ns']):
            signal = 'slower'
        elif float(b['high_ns']) < float(a['low_ns']):
            signal = 'faster'
        else:
            signal = 'overlap'
        delta = []
        for field in ('peak_less_result', 'requested_bytes', 'compose_only',
                      'compose_bytes', 'edge_bytes'):
            if not a[field] or not b[field]:
                delta.append('NA')
            else:
                delta.append(round(float(b[field])-float(a[field]), 3))
        yield [name, round(float(b['cpu_ns']) / float(a['cpu_ns']), 4), signal, *delta]


if __name__ == '__main__':
    old, new, group = sys.argv[1:]
    results = list(compare(load(old, group), load(new, group)))
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['case', 'cpu_ratio', 'ranges', 'delta_peak_less_result',
                     'delta_requested', 'delta_compose_only', 'delta_compose_bytes',
                     'delta_edge_bytes'])
    writer.writerows(results)
