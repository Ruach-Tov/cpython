"""Compare the width-four bypass with imported copies in the same process."""
import csv
import random
import sys
from statistics import median
from time import process_time_ns

import rolling_cases as plain


def variance(xs, w):
    return [(w*sum(x*x for x in xs[i-w:i]) - sum(xs[i-w:i])**2)/(w*w)
            for i in range(w, len(xs)+1)]


def covariance(xs, ys, w):
    return [(w*sum(x*y for x, y in zip(xs[i-w:i], ys[i-w:i]))
             - sum(xs[i-w:i])*sum(ys[i-w:i]))/(w*w)
            for i in range(w, len(xs)+1)]


def raw_variance(xs, w):
    return [sum(x**2 for x in xs[i-w:i])/w - (sum(xs[i-w:i])/w)**2
            for i in range(w, len(xs)+1)]


def sample(data, size):
    result = []
    for k in range(len(data)-size+1):
        result.append((size*sum(z**2 for z in data[k:k+size]) -
                       sum(data[k:k+size])**2)/(size*(size-1)))
    return result


def sample_cov(a, b, width):
    return [(width*sum(t*u for u, t in zip(b[j:j+width], a[j:j+width]))
             - sum(a[j:j+width])*sum(b[j:j+width]))/(width*(width-1))
            for j in range(len(a)-width+1)]


def difference_energy(xs, ys, w):
    return [sum((x-y)**2 for x, y in zip(xs[i-w:i], ys[i-w:i]))
            for i in range(w, len(xs)+1)]


if __name__ == '__main__':
    assert sys._xoptions.get('weave') == 'on'
    rng = random.Random(918)
    with open('rolling_gate.csv','w',newline='') as output:
        writer = csv.writer(output, lineterminator='\n')
        writer.writerow(['case','pair','plain_cpu_ns','guarded_cpu_ns'])
        for original in plain.DEVELOP + plain.HELD:
            guarded = globals()[original.__name__]
            data = plain.inputs(original)
            assert guarded(*data, 1024) == original(*data, 1024)
            assert guarded(*data, 4) == original(*data, 4)
            ratios = []
            for trial in range(31):
                times = {}
                for fn in rng.sample([original, guarded], 2):
                    start = process_time_ns()
                    for _ in range(3):
                        fn(*data, 4)
                    times[fn] = (process_time_ns() - start)/3
                ratios.append(times[original]/times[guarded])
                writer.writerow([original.__name__,trial,times[original],times[guarded]])
            print(original.__name__,round(median(ratios),3))
