"""Unmodified external printer and deterministic input kernels."""
import contextlib
import csv
import io
import json
from pathlib import Path
import sys

lab = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(lab))
from measure import cases, digest
from ensemble import holdouts


def schedule():
    from amortization.amortize import main
    old = sys.argv
    sys.argv = ['amortize', '-P', '250000', '-r', '0.06', '-n', '360', '-s']
    try:
        with contextlib.redirect_stdout(io.StringIO()) as out:
            main()
        return out.getvalue().encode()
    finally:
        sys.argv = old


def inputs():
    yield 'schedule', 1, schedule
    n = 4096
    rows = [(100000 + i, 1000 + (i * 13) % 8000, 300 + i % 500)
            for i in range(n)]
    stamps = [f'2026-01-01T{i%24:02}:{i%60:02}:{i*7%60:02}Z' for i in range(n)]
    lines = [f'{k:06}{x:04}{y:04}' for k, x, y in rows]
    packets = [f'AA{k:06X}{x:04X}{y:04X}' for k, x, y in rows]
    stream = io.StringIO()
    csv.writer(stream).writerows((*row, 'class, A') for row in rows)
    data = stream.getvalue()
    doc = json.dumps([dict(key=k, x=x, y=y) for k, x, y in rows])
    numeric = json.dumps(lines)

    def clock():
        return [int(s[11:13])*3600 + int(s[14:16])*60 + int(s[17:19]) for s in stamps]

    def clock10():
        return [int(s[11:13], 10)*3600 + int(s[14:16], 10)*60 + int(s[17:19], 10)
                for s in stamps]

    def fixed():
        return [int(s[6:10])*3 + int(s[10:14]) for s in lines]

    def fixed10():
        return [int(s[6:10], 10)*3 + int(s[10:14], 10) for s in lines]

    def packet():
        return [int(s[8:12], 16)*3 + int(s[12:16], 16) for s in packets]

    def csv_score():
        return [int(x)*3 + int(y) for _, x, y, _ in csv.reader(io.StringIO(data))]

    def json_score():
        return [r['x']*3 + r['y'] for r in json.loads(doc)]

    def json_fixed():
        return [int(s[6:10], 10)*3 + int(s[10:14], 10) for s in json.loads(numeric)]

    def boxed():
        return [int(s[2:8], 16) for s in packets]

    def rendered():
        return [f'ID={int(s[2:8], 16):06d}' for s in packets]

    yield 'timestamp', n, clock
    yield 'timestamp10', n, clock10
    yield 'fixed', n, fixed
    yield 'fixed10', n, fixed10
    yield 'packet', n, packet
    yield 'csv_score', n, csv_score
    yield 'json_score', n, json_score
    yield 'json_fixed', n, json_fixed
    yield 'boxed', n, boxed
    yield 'rendered', n, rendered


def references():
    refs = {}
    for name in ('dev', 'holdout'):
        with (lab.parent / 'data_ensemble' / (name+'-life.csv')).open() as f:
            refs.update((r['case'], r['sha256']) for r in csv.DictReader(f))
    with (lab / 'pool/raw/coverage.csv').open() as f:
        refs.update((r['case'], r['sha256']) for r in csv.DictReader(f))
    assert len(refs) == 30
    return refs
