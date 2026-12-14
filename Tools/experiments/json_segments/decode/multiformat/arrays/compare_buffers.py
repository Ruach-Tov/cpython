"""On 3.16 compare native buffers with an ordinary typed array producer."""
from array import array
import csv
import io
import json
import os
import random
from statistics import median
import sys
from time import process_time_ns

from arrays import Matrix, project


def documents():
    rows = [dict(keep=i%4 == 0, x=i/7, y=i/13, count=i, price=123, label=i%2)
            for i in range(1000)]
    yield 'json', json.dumps(rows)
    buf = io.StringIO(newline='')
    w = csv.writer(buf)
    w.writerow(rows[0])
    for row in rows:
        w.writerow([int(row['keep']), row['x'], row['y'], row['count'],
                    row['price'], row['label']])
    yield 'csv', buf.getvalue()


def ordinary(doc, source, dtype):
    result = array('f' if dtype == 'float32' else 'd')
    if source == 'json':
        for r in json.loads(doc):
            if r['keep']:
                result.extend((r['x'], r['y'], r['count']*r['price'], r['label']))
    else:
        rows = csv.reader(io.StringIO(doc, newline=''))
        next(rows)
        for keep, x, y, n, price, label in rows:
            if int(keep):
                result.extend((float(x), float(y), int(n)*int(price), int(label)))
    return result


def run():
    rng = random.Random(703)
    projection = project(('x','text','x'), ('y','text','y'),
                         ('gross','int','count*price'), ('label','int','label'),
                         where='keep')
    out = csv.writer(sys.stdout, lineterminator='\n').writerow
    out(['source','dtype','cpu','round','array_ns','weave_ns'])
    for source, doc in documents():
        for dtype in ('float32','float64'):
            matrix = Matrix(projection, source, dtype)
            methods = (lambda d: ordinary(d,source,dtype), matrix.buffer)
            expected = bytes(methods[0](doc))
            assert matrix.native(doc) == expected
            ratios = []
            for cpu in range(1,6):
                os.sched_setaffinity(0, {cpu})
                group = []
                for i in range(12):
                    times = [0,0]
                    for k in rng.sample(range(2),2):
                        fn = methods[k]
                        t = process_time_ns()
                        data = fn(doc)
                        times[k] = process_time_ns()-t
                        assert bytes(data) == expected
                        del data
                    out([source,dtype,cpu,i,*times])
                    group.append(times[0]/times[1])
                ratios.append(median(group))
            print(source, dtype, *[round(fn(ratios),3) for fn in (median,min,max)],
                  file=sys.stderr)


if __name__ == '__main__':
    run()
