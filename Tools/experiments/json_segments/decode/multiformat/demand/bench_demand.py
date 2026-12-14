"""Compare compiled plans with prior events and tree reductions."""
import csv
from statistics import median
import os
import random
import sys
from time import process_time_ns
from xml.etree import ElementTree as ET

import _requests
import demand
import measure
import weave


def cases():
    for n, width in [(2048, 2), (256, 40)]:
        for kind, doc in measure.inputs(n, width):
            if kind.startswith('xml'):
                prefix = '@' if kind == 'xml_attributes' else ''
                fields = dict(a=(prefix+'price',), b=(prefix+'quantity',))
                plan = demand.compile_plan('row', fields, 'a*b')
                prior = weave.bind(weave.compile_sum(), kind, 'price', 'quantity')
                yield kind+str(width), doc, plan, prior, lambda d: measure.baseline(kind, d)

    fields = dict(a=('order','price'), b=('order','@qty'), c=('@tax',),
                  again=('order','price'), unused=('notes',))
    plan = demand.compile_plan('row', fields, 'a*b+c', 'again*again', 'b-c')
    assert len(plan.paths) == 3 and len(plan.edges) == 4

    def tree(d):
        x = y = z = 0
        for row in ET.fromstring(d):
            if row.tag == 'row':
                order = row.find('order')
                a, b, c = int(order.findtext('price')), int(order.attrib['qty']), int(row.attrib['tax'])
                x += a*b+c
                y += a*a
                z += b-c
        return x, y, z

    for width in (0, 38):
        noise = ''.join(f'<k{i}>999</k{i}>' for i in range(width))
        doc = '<r>'+''.join(f'<row tax="{i%3}"><order qty="{i%11}"><price>{i+300}</price>'
                            f'{noise}</order></row>' for i in range(512))+'</r>'
        yield 'nested_'+str(width), doc, plan, None, tree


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
            assert ET.fromstring(doc, parser=plan.parser()) == expected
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
