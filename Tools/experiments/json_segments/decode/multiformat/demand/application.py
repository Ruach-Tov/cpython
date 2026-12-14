"""Compare the same Python function before and after lowering."""
import csv
import os
from pathlib import Path
import random
from statistics import median
import sys
from time import process_time_ns
from xml.etree import ElementTree as ET

import _requests
import example
import lower

def single(doc):
    x = y = z = 0
    for row in ET.fromstring(doc):
        if row.tag == 'row':
            order = row.find('order')
            a = int(order.findtext('price'))
            b = int(order.findtext('qty'))
            c = int(row.attrib['tax'])
            x += a*b+c
            y += a*a
            z += b-c
    return x, y, z


ns, plans = lower.load(Path('example.py').read_text())
plan = plans['totals']
rows = []
for width in (0, 38):
    noise = ''.join(f'<k{i}>999</k{i}>' for i in range(width))
    doc = '<r>'+''.join(f'<row tax="{i%3}"><order><price>{i+300}</price>'
                        f'<qty>{i%11}</qty>{noise}</order></row>' for i in range(512))+'</r>'
    expected = example.totals(doc)
    assert ET.fromstring(doc, parser=plan.parser()) == expected
    jobs = [example.totals, single, ns['totals']]
    info = []
    for fn in jobs:
        fn(doc)
        value, calls, size = _requests.measure(lambda: fn(doc))
        assert value == expected
        info.extend((calls, size))
    ratios = [[], []]
    for cpu in range(1, 6):
        os.sched_setaffinity(0, {cpu})
        rng = random.Random(53+cpu)
        samples = [[], []]
        for i in range(16):
            times = [0, 0, 0]
            order = rng.sample(range(3), 3)
            for k in order:
                start = process_time_ns()
                result = jobs[k](doc)
                times[k] = process_time_ns()-start
                assert result == expected
            for k in range(2):
                samples[k].append(times[k]/times[2])
            rows.append([width, cpu, i, "".join(map(str, order)), *times, *info])
        for k in range(2):
            ratios[k].append(median(samples[k]))
    for r in ratios:
        print(width, median(r), min(r), max(r), info, file=sys.stderr)
writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow('unused cpu round order tree_ns single_ns demand_ns tree_calls tree_bytes single_calls single_bytes demand_calls demand_bytes'.split())
writer.writerows(rows)
