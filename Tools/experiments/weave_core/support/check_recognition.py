"""Compare return types, values, exceptions and final matrix contents."""
from collections import Counter
from pathlib import Path
from struct import pack
from subprocess import check_output
import sys

from compiler import compile_source
from recognition_cases import cases, observe, reference, w


def check():
    assert check_output([sys.executable, 'recognition_cases.py']) == Path('recognition.freeze').read_bytes()
    tally = Counter()
    forms = {}
    for family, j, source, positive in cases():
        ref = reference(source)
        forced = compile_source(source, automatic=False)
        auto = compile_source(source)
        assert bool(forced.normalized) == positive, (family, j)
        if positive:
            assert forms.setdefault(family, forced.normalized) == auto.normalized == forced.normalized
        for n in (3, 5, 6, 7):
            for seed in (17, 101):
                expected = observe(ref, n, seed)
                for fn in (forced, auto):
                    assert observe(fn, n, seed) == expected, (family, j, n)
                    assert (fn.trace != ['original']) == positive
                    tally['comparisons'] += 1
                if positive:
                    assert forced.trace and 'direct' not in forced.trace
                    assert (auto.trace == ['direct']) == (n < auto.crossover)
        tally['accepted' if positive else 'declined'] += 1
    assert len(set(forms.values())) == len(forms) == 9
    print(tally)


EXAMPLE = """def expected_cost(costs):
    employees = len(costs)
    expense = 0
    for assignment in permutations(range(employees)):
        expense += sum(costs[worker][assignment[worker]]
                       for worker in range(employees))
    return expense / factorial(employees)
"""


def extra():
    g = compile_source(EXAMPLE, automatic=False)
    assert g.output_division
    ns = vars(w).copy()
    exec(EXAMPLE, ns)
    ref = ns["expected_cost"]
    for n in range(1, 8):
        for scale in (1, -(2**53+1), 10**300, 10**350):
            a = [[scale*x for x in row] for row in w.matrix(n, n)]
            try:
                x = ref(a)
            except OverflowError:
                try:
                    g(a)
                except OverflowError:
                    continue
                raise AssertionError('lost overflow')
            y = g(a)
            assert type(y) is float and pack('d', x) == pack('d', y)
            assert g.trace != ['original']
    direct = EXAMPLE.replace('expense += sum(costs[worker][assignment[worker]]\n'
                             '                       for worker in range(employees))',
                             'for worker in range(employees):\n'
                             '            expense += costs[worker][assignment[worker]]')
    h = compile_source(direct, automatic=False)
    assert h.normalized == g.normalized
    assert h(w.matrix(6, 13)) == ref(w.matrix(6, 13))
    for old, new in [('employees =', 'sum = max\n    employees ='),
                     ('expense = 0', 'expense = 1'),
                     ('/ factorial(employees)', '/ (factorial(employees)+1)'),
                     ('range(employees)):', 'range(employees), 2):')]:
        assert compile_source(EXAMPLE.replace(old, new)).normalized is None
    print('Integer division boundary, equivalent loop and rejection probes passed')


if __name__ == '__main__':
    check()
    extra()
