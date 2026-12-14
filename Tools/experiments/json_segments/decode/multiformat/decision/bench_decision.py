"""One shared price, separate sale, return and inventory consumers."""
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

flags = ('sold', 'returned', 'available')
keys = ('price', 'qty', 'fee', 'credit', 'cost', 'units', 'reserve', 'loss')
fields = {k: (k,) for k in flags + keys}
formulas = ('price*qty+fee', 'price*qty-credit', 'cost*units+reserve-loss')
conditions = ('sold', 'returned', 'available and not sold')


def cases():
    for pct in (10, 50, 100):
        rng = random.Random(123)
        states = [tuple(int(rng.randrange(100) < pct) for _ in flags) for i in range(500)]
        for order in ('first', 'last'):
            names = flags + keys if order == 'first' else keys + flags
            rows = []
            for i, state in enumerate(states):
                row = dict(zip(flags, state))
                row.update(zip(keys, range(120000+i, 120008+i)))
                rows.append({k: row[k] for k in names})
            yield 'json', order, pct, json.dumps(rows)
            buf = io.StringIO(newline='')
            w = csv.DictWriter(buf, names)
            w.writeheader()
            w.writerows(rows)
            yield 'csv', order, pct, buf.getvalue()
            yield 'xml', order, pct, '<r>'+''.join('<row>'+''.join(
                f'<{k}>{v}</{k}>' for k,v in row.items())+'</row>' for row in rows)+'</r>'


def reference(kind, doc):
    if kind == 'json':
        rows = json.loads(doc)
    elif kind == 'csv':
        rows = csv.DictReader(io.StringIO(doc, newline=''))
    else:
        rows = ET.fromstring(doc)
    sales = returns = inventory = 0
    for row in rows:
        get = row.findtext if kind == 'xml' else row.__getitem__
        sold, returned = int(get('sold')), int(get('returned'))
        if sold or returned:
            gross = int(get('price'))*int(get('qty'))
            if sold:
                sales += gross+int(get('fee'))
            if returned:
                returns += gross-int(get('credit'))
        if int(get('available')) and not sold:
            inventory += int(get('cost'))*int(get('units'))+int(get('reserve'))-int(get('loss'))
    return sales, returns, inventory
def run(seed):
    out = csv.writer(sys.stdout, lineterminator='\n').writerow
    out('kind position pct cpu round eager early python'.split())
    plans = [compile_plan(fields, *formulas, where=conditions, withdraw=w) for w in (False, True)]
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
