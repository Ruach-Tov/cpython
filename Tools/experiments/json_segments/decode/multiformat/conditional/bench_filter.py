"""Same filter and arithmetic, with and without early demand withdrawal."""
import csv
import io
import json
import os
import random
from statistics import median
import sys
from time import process_time_ns
from xml.etree import ElementTree as ET

from unified import compile_plan

keys = tuple('abcdefgh')
fields = {key: (key,) for key in (*keys, 'active')}
formula = 'a*b+c*d+e*f+g*h'


def cases():
    for pct in (0, 10, 50, 100):
        flags = [i < pct*5 for i in range(500)]
        random.Random(97).shuffle(flags)
        for position in ('first', 'last'):
            names = ('active', *keys) if position == 'first' else (*keys, 'active')
            rows = []
            for i, flag in enumerate(flags):
                values = dict(zip(keys, range(120000+i, 120008+i)), active=int(flag))
                rows.append({k: values[k] for k in names})
            for kind in ('json', 'csv', 'xml'):
                if kind == 'json':
                    doc = json.dumps([{**r, 'active': bool(r['active'])} for r in rows])
                elif kind == 'csv':
                    buf = io.StringIO(newline='')
                    writer = csv.DictWriter(buf, names)
                    writer.writeheader()
                    writer.writerows(rows)
                    doc = buf.getvalue()
                else:
                    doc = '<r>'+''.join('<row>'+''.join(f'<{k}>{v}</{k}>' for k, v in row.items())
                                        +'</row>' for row in rows)+'</r>'
                yield kind, position, pct, doc


def reference(kind, doc):
    if kind == 'json':
        rows = json.loads(doc)
    elif kind == 'csv':
        rows = csv.DictReader(io.StringIO(doc, newline=''))
    else:
        rows = ET.fromstring(doc)
    total = 0
    for row in rows:
        if kind == 'xml':
            if not int(row.findtext('active')):
                continue
            a,b,c,d,e,f,g,h = (int(row.findtext(k)) for k in keys)
        else:
            if not int(row['active']):
                continue
            a,b,c,d,e,f,g,h = (int(row[k]) for k in keys)
        total += a*b+c*d+e*f+g*h
    return (total,)


def run(seed):
    out = csv.writer(sys.stdout, lineterminator='\n').writerow
    out('kind position pct cpu round eager early python'.split())
    plans = [compile_plan(fields, formula, where='active', withdraw=w) for w in (False, True)]
    for kind, position, pct, doc in cases():
        bindings = [getattr(p, kind)() for p in plans]
        expected = reference(kind, doc)
        assert all(b.native(doc) == expected for b in bindings)
        jobs = [*bindings, lambda text: reference(kind, text)]
        for cpu in range(1, 6):
            os.sched_setaffinity(0, {cpu})
            rng = random.Random(seed+cpu)
            for i in range(16):
                times = [0]*3
                for k in rng.sample(range(3), 3):
                    fn = jobs[k]
                    start = process_time_ns()
                    result = fn(doc)
                    times[k] = process_time_ns()-start
                    assert result == expected
                out([kind, position, pct, cpu, i, *times])
        sys.stdout.flush()


def report():
    data = {}
    for r in csv.DictReader(sys.stdin):
        key = (r['kind'], r['position'], r['pct'])
        data.setdefault(key, {}).setdefault(r['cpu'], []).append(r)
    out = csv.writer(sys.stdout, lineterminator='\n').writerow
    out('kind position pct eager low high python low_python high_python'.split())
    for key, cpus in data.items():
        assert len(cpus) == 5 and all(len(rows) == 16 for rows in cpus.values())
        result = []
        for ref in ('eager', 'python'):
            v = [median(int(r[ref])/int(r['early']) for r in rows) for rows in cpus.values()]
            result.extend(round(f(v),4) for f in (median, min, max))
        out([*key, *result])


if __name__ == '__main__':
    report() if len(sys.argv) == 1 else run(int(sys.argv[1]))
