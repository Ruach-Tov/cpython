"""Large-n oracle using double centering, outside the compiler."""
from fractions import Fraction
from verify import plan
import workloads as w


def centered(a):
    n = len(a)
    rows = list(map(sum, a))
    cols = list(map(sum, zip(*a)))
    total = sum(rows)
    squares = sum((n*n*x - n*(rows[i]+cols[j]) + total)**2
                  for i, row in enumerate(a) for j, x in enumerate(row))
    return Fraction(total, n), Fraction(squares, n**4*(n-1))


mean, variance = plan(w.mean), plan(w.variance)
count = 0
for n in (2, 3, 5, 8, 16, 32, 64, 128):
    for seed in range(6):
        a = w.matrix(n, seed)
        if seed % 2:
            a = [[10**90 + x*10**35 for x in row] for row in a]
        assert (mean(a), variance(a)) == centered(a)
        assert 'original' not in mean.trace + variance.trace
        count += 2
print(count, 'exact comparisons passed')
