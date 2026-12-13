"""Report process medians and within-round paired speedups."""
import csv
from statistics import median
import sys

data = {}
for path in sys.argv[1:]:
    with open(path) as source:
        for row in csv.DictReader(source):
            key = (path, row['sink'], row['producer'])
            data.setdefault(key, {})[int(row['round'])] = float(row['ns_each'])

writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(['sink', 'producer', 'ns', 'min_ns', 'max_ns', 'time_vs_native', 'low', 'high'])
for sink in ('str', 'utf8'):
    for producer in ('fstring', 'format', 'native', 'adapter'):
        times, ratios = [], []
        for path in sys.argv[1:]:
            values = data[path, sink, producer]
            native = data[path, sink, 'native']
            if values.keys() != native.keys() or len(values) != 21:
                raise ValueError(path)
            times.append(median(values.values()))
            ratios.append(median(t / native[i] for i, t in values.items()))
        writer.writerow([sink, producer, *[round(fn(seq), 3) for seq in (times, ratios)
                                           for fn in (median, min, max)]])
