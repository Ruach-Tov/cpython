"""Run development checks or the complete frozen suite."""
import inspect
import json
import hashlib
import sys
from pathlib import Path
from fractions import Fraction

import workloads as w
from compiler import compile_source


def plan(f, automatic=False):
    return compile_source(inspect.getsource(f), automatic=automatic)


def check(held=False):
    frozen = json.loads(Path('frozen.json').read_text())
    assert hashlib.sha256(Path(w.__file__).read_bytes()).hexdigest() == frozen['sha256']
    cases = w.DEVELOP + (w.HELD + w.CONTROL if held else ())
    for f in cases:
        g = plan(f)
        answers = []
        for n in range(3, 8):
            for seed in range(5):
                a = w.matrix(n, seed)
                value = g(a)
                assert type(value) is Fraction and value == f(a)
                assert (g.trace == ['original']) == (f in w.CONTROL)
                answers.append(str(value))
        assert answers == frozen['results'][f.__name__]
        print(f.__name__, g.trace)
        for n in range(3, 7):
            for scale in (0, 1, 10**80):
                a = tuple(tuple(scale*(i-j) for j in range(n)) for i in range(n))
                assert g(a) == f(a)
    for f in w.DEVELOP[:3]:
        g = plan(f)
        for a in ([], [[8]], [[2, 3], [3, -4]]):
            assert g(a) == f(a)

    class Watch(list):
        def __getitem__(self, i):
            events.append(i)
            return super().__getitem__(i)

    g = plan(w.mean)
    events = []
    a = Watch(w.matrix(4, 1))
    expected = w.mean(a)
    reference = events.copy()
    events.clear()
    assert g(a) == expected and events == reference and g.trace == ['original']
    for a in ([[True]], [[Fraction(3)]], [[1.0]], [[1], [2]]):
        try:
            expected = w.mean(a)
        except (IndexError, TypeError) as error:
            try:
                g(a)
            except type(error):
                pass
            else:
                raise AssertionError
        else:
            assert g(a) == expected
        assert g.trace == ['original']

    # Reusing one position twice differs from sampling two distinct images.
    for inner in ('a[0][p[0]] * a[1][p[0]]', 'a[0][p[0]] * a[1][p[1]]',
                  'a[p[0]][p[1]] * a[p[2]][p[3]]'):
        s = inspect.getsource(w.mean).replace('sum(a[i][p[i]] for i in range(n))', inner)
        g = compile_source(s, automatic=False)
        ns = vars(w).copy()
        exec(s, ns)
        a = w.matrix(5, 9)
        assert g(a) == ns['mean'](a)
        assert (g.trace == ['original']) == ('p[3]' in inner)


if __name__ == '__main__':
    check('--all' in sys.argv)
