"""Preserve the exact decimal spelling of 16 features, plus a label."""
import csv
import io
import os
import random
from statistics import median
import sys
from time import process_time_ns

from transduce import project

names = ['f%d'%i for i in range(16)]
labels = names + ['target']
projection = project(*[(key,'text',key) for key in labels], where='keep')
run = projection.bind('csv','csv')


def positional(doc):
    stream = io.StringIO(newline='')
    write = csv.writer(stream).writerow
    write(labels)
    rows = csv.reader(io.StringIO(doc, newline=''))
    header = next(rows)
    keep = header.index('keep')
    columns = [header.index(k) for k in labels]
    for row in rows:
        if int(row[keep]):
            write([row[i] for i in columns])
    return stream.getvalue()


def make(pct, late):
    buf = io.StringIO(newline='')
    write = csv.writer(buf).writerow
    header = names + ['unused%d'%i for i in range(22)] + ['target']
    random.Random(51).shuffle(header)
    header.insert(39 if late else 0, 'keep')
    write(header)
    for i in range(1000):
        row = dict.fromkeys(header, '0.555000')
        for j, name in enumerate(names):
            row[name] = ('-0.0', '1.0e-15', '', '0.0070', str(i*j/17))[j%5]
        row.update(target=i%2, keep=int(i%100 < pct))
        write([row[k] for k in header])
    return buf.getvalue()


rng = random.Random(90)
raw = csv.writer(sys.stdout, lineterminator='\n').writerow
raw(['keep_position','pct','cpu','round','reader_ns','weave_ns'])
for late in (False, True):
    for pct in (10, 100):
        doc = make(pct, late)
        expected = positional(doc)
        assert expected == run.native(doc) == run.reference(doc)
        ratios = []
        order = 'last' if late else 'first'
        for cpu in range(1, 6):
            group = []
            os.sched_setaffinity(0, {cpu})
            for i in range(16):
                times = [0, 0]
                for k in rng.sample(range(2), 2):
                    job = (positional, run)[k]
                    start = process_time_ns()
                    got = job(doc)
                    times[k] = process_time_ns()-start
                    assert got == expected
                    del got
                raw([order, pct, cpu, i, *times])
                group.append(times[0]/times[1])
            ratios.append(median(group))
        print(order, pct, *[round(fn(ratios),3) for fn in (median,min,max)], file=sys.stderr)
