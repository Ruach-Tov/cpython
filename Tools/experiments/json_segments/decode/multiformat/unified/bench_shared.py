"""Paired CPU timings for the same program bound to several inputs."""
import csv
import io
import json
import os
import random
from statistics import median
import sys
from time import process_time_ns
from xml.etree import ElementTree as ET

import _requests
import example
import measure
import unified
import weave


def nested(n, width):
    noise = {f'k{i}': i for i in range(width)}
    rows = [dict(order=dict(price=300+i, qty=i%11, **noise), tax=i%3) for i in range(n)]
    yield 'json', json.dumps(rows)
    stream = io.StringIO(newline='')
    writer = csv.writer(stream)
    writer.writerow(['tax', 'order.qty', *noise, 'order.price'])
    for i in range(n):
        writer.writerow([i%3, i%11, *noise.values(), 300+i])
    yield 'csv', stream.getvalue()
    extra = ''.join(f'<{k}>{v}</{k}>' for k, v in noise.items())
    yield 'xml', '<r>'+''.join(
        f'<row tax="{i%3}"><order><price>{300+i}</price><qty>{i%11}</qty>{extra}</order></row>'
        for i in range(n))+'</r>'


def single(kind, doc):
    x = y = z = 0
    if kind == 'json':
        rows = json.loads(doc)
    elif kind == 'csv':
        rows = csv.DictReader(io.StringIO(doc, newline=''))
    else:
        rows = ET.fromstring(doc)
    for row in rows:
        if kind == 'json':
            order = row['order']
            a, b, c = order['price'], order['qty'], row['tax']
        elif kind == 'csv':
            a, b, c = int(row['order.price']), int(row['order.qty']), int(row['tax'])
        else:
            order = row.find('order')
            a, b, c = int(order.findtext('price')), int(order.findtext('qty')), int(row.attrib['tax'])
        x += a*b+c
        y += a*a
        z += b-c
    return x, y, z


def cases():
    flat = unified.compile_plan(dict(a=('price',), b=('quantity',)), 'a*b')
    for width in (2, 40):
        for kind, doc in measure.inputs(2048 if width == 2 else 256, width):
            bound = {'json': flat.json, 'csv': flat.csv, 'xml_children': flat.xml,
                     'xml_attributes': lambda: flat.xml(attributes=flat.paths)}[kind]()
            prior = weave.bind(weave.compile_sum(), kind, 'price', 'quantity')
            yield kind+str(width), doc, bound, prior, lambda d: measure.baseline(kind, d)
    p = example.plan
    for width in (0, 38):
        for kind, doc in nested(512, width):
            bound = {'json': p.json, 'csv': p.csv, 'xml': lambda: p.xml(attributes=[('tax',)])}[kind]()
            yield 'nested_'+kind+str(width), doc, bound, None, lambda d: single(kind, d)

def run(seed):
    out = csv.writer(sys.stdout, lineterminator='\n').writerow
    out('shape cpu round variant ns calls bytes'.split())
    for cpu in range(1, 6):
        os.sched_setaffinity(0, {cpu})
        rng = random.Random(seed + cpu)
        for name, doc, plan, prior, tree in cases():
            jobs = dict(tree=lambda: tree(doc), demand=lambda: plan(doc))
            if prior:
                jobs['prior'] = lambda: prior(doc)
            expected = plan.reference(doc)
            assert plan.native(doc) == expected
            info = {}
            for label, fn in jobs.items():
                fn()
                value, calls, size = _requests.measure(fn)
                assert (value if isinstance(value, tuple) else (value,)) == expected
                info[label] = calls, size
            for j in range(16):
                for label in rng.sample(list(jobs), len(jobs)):
                    fn = jobs[label]
                    start = process_time_ns()
                    fn()
                    fn()
                    out([name, cpu, j, label, (process_time_ns()-start)/2, *info[label]])
            sys.stdout.flush()


def report():
    groups = {}
    for r in csv.DictReader(sys.stdin):
        groups.setdefault(r['shape'], {}).setdefault(r['variant'], {}).setdefault(r['cpu'], []).append(r)
    out = csv.writer(sys.stdout, lineterminator='\n').writerow
    out('shape reference speedup low high demand_calls demand_bytes'.split())
    for shape, variants in groups.items():
        direct = variants.pop('demand')
        assert len(direct) == 5
        for ref, cpus in variants.items():
            ratios = []
            for cpu, rows in direct.items():
                assert len(rows) == len(cpus[cpu]) == 16
                ratios.append(median(float(a['ns'])/float(b['ns'])
                                     for a, b in zip(cpus[cpu], rows, strict=True)))
            out([shape, ref, *[round(f(ratios), 4) for f in (median, min, max)],
                 *[median(int(r[k]) for rows in direct.values() for r in rows)
                   for k in ('calls', 'bytes')]])


if __name__ == '__main__':
    report() if len(sys.argv) == 1 else run(int(sys.argv[1]))
