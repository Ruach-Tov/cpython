"""Time complete transformations to live, C-contiguous NumPy arrays."""
import csv
import io
import os
import random
from statistics import median
import sys
from time import process_time_ns
import tracemalloc
import numpy as np

from arrays import Matrix, project

features = ['f%d' % i for i in range(16)]
columns = features + ['target']


def document(case):
    keys = features + ['junk%d'%j for j in range(22)] + ['target']
    random.Random(121).shuffle(keys)
    keys.insert(39 if case == 'late' else 0, 'keep')
    buf = io.StringIO(newline='')
    write = csv.writer(buf).writerow
    write(keys)
    for i in range(1000):
        r = dict.fromkeys(keys, '0.13579')
        for j, key in enumerate(features):
            x = (i-499)*(j+1)/137
            r[key] = (format(x, '.12e') if case == 'scientific' else format(x, '.6f'))
        r.update(keep=int(case not in ('early','late') or i % 10 == 0), target=i%2)
        write([r[k] for k in keys])
    return buf.getvalue()


def jobs(case, dtype, doc, reuse):
    filtered = case in ('early','late')
    plan = project(*[(key,'text',key) for key in columns], where='keep' if filtered else None)
    compiled = Matrix(plan, dtype=dtype)

    def reader(doc):
        rows = csv.reader(io.StringIO(doc, newline=''))
        header = next(rows)
        keep = header.index('keep')
        indices = [header.index(k) for k in columns]
        return np.asarray([[float(r[j]) for j in indices] for r in rows
                           if not filtered or int(r[keep])], dtype=dtype).reshape(-1,len(columns))

    prepared = io.StringIO(doc, newline='') if reuse else None

    def loadtxt(doc):
        stream = prepared if reuse else io.StringIO(doc, newline='')
        if reuse:
            stream.seek(0)
        header = next(csv.reader(stream))
        indices = [header.index(k) for k in columns]
        if filtered:
            indices.insert(0, header.index('keep'))
        a = np.loadtxt(stream, delimiter=',', usecols=indices, dtype=dtype, ndmin=2)
        return a[a[:,0] != 0, 1:] if filtered else a

    return reader, loadtxt, compiled


def measure():
    rng = random.Random(65)
    raw = csv.writer(sys.stdout, lineterminator='\n').writerow
    summary = csv.writer(sys.stderr, lineterminator='\n').writerow
    raw(['case','dtype','cpu','round','reader_ns','loadtxt_ns','weave_ns'])
    summary(['case','dtype','against','speedup','min','max','baseline_peak','weave_peak','matrix_bytes'])
    for case in ('fixed','early','late','scientific'):
        doc = document(case)
        for dtype in ('float64','float32'):
            methods = jobs(case, dtype, doc, '--reuse' in sys.argv)
            expected = methods[0](doc)
            assert methods[-1].native(doc) == expected.tobytes()
            peaks = []
            for job in methods:
                x = job(doc)
                assert x.tobytes() == expected.tobytes() and x.shape == expected.shape
                assert x.flags.c_contiguous and x.dtype == dtype
                del x
                tracemalloc.start()
                x = job(doc)
                peaks.append(tracemalloc.get_traced_memory()[1])
                tracemalloc.stop()
                del x
            ratios = [[], []]
            for cpu in range(1,6):
                os.sched_setaffinity(0, {cpu})
                samples = [[], []]
                for i in range(12):
                    times = [0]*3
                    for k in rng.sample(range(3), 3):
                        job = methods[k]
                        start = process_time_ns()
                        x = job(doc)
                        times[k] = process_time_ns()-start
                        assert x.shape == expected.shape and x.tobytes() == expected.tobytes()
                        del x
                    raw([case,dtype,cpu,i,*times])
                    for k in (0,1):
                        samples[k].append(times[k]/times[2])
                for k in (0,1):
                    ratios[k].append(median(samples[k]))
            for k,name in enumerate(('reader','loadtxt')):
                summary([case,dtype,name,*[round(fn(ratios[k]),3) for fn in (median,min,max)],
                         peaks[k],peaks[2],expected.nbytes])


if __name__ == '__main__':
    measure()
