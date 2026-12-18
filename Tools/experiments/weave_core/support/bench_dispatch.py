"""Rotate direct, forced reduction and automatic dispatch in paired rounds."""
import csv
from statistics import median

import workloads as w
from bench import timer
from verify import plan


def bench():
    with open('dispatch.csv', 'w') as stream:
        out = csv.writer(stream)
        out.writerow(['case', 'n', 'choice', 'pair', 'source_us', 'forced_us', 'auto_us'])
        for f in w.DEVELOP + w.HELD + w.CONTROL:
            auto, forced = plan(f, True), plan(f)
            for n in range(4, 9):
                a = w.matrix(n, 1234)
                assert f(a) == auto(a) == forced(a)
                route = auto.trace[0].split()[0]
                timers = [timer(lambda fn=fn: fn(a)) for fn in (f, forced, auto)]
                ratios = []
                for pair in range(9):
                    row = [0]*3
                    for j in range(3):
                        k = (pair+j) % 3
                        row[k] = timers[k]()
                    out.writerow([f.__name__, n, route, pair, *row])
                    ratios.append((row[0]/row[2], row[1]/row[2], row[0]/row[1]))
                print(f.__name__, n, route, *(round(median(c), 3)
                                               for c in zip(*ratios)), flush=True)


if __name__ == '__main__':
    bench()
