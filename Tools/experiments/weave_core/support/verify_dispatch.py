"""Differential tests for automatic dispatch and its guard ordering."""
import inspect
import json
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import workloads as w
from compiler import compile_source
from verify import plan


def check():
    results = json.loads(Path('frozen.json').read_text())['results']
    for f in w.DEVELOP + w.HELD + w.CONTROL:
        g = plan(f, True)
        print(f.__name__, g.model, g.crossover)
        answers = []
        for n in range(3, 8):
            for seed in range(5):
                a = w.matrix(n, seed)
                answer = g(a)
                assert type(answer) is Fraction and answer == f(a)
                answers.append(str(answer))
                if f in w.CONTROL:
                    assert g.trace == ['original']
                elif n < g.crossover:
                    assert g.trace == ['direct']
                else:
                    assert g.trace not in (['direct'], ['original'])
        assert answers == results[f.__name__]
        if f not in w.CONTROL:
            with patch('_weave.compiler.Matrix', side_effect=AssertionError):
                assert g(w.matrix(4, 0)) == f(w.matrix(4, 0))
                assert g.trace == ['direct']

    g = plan(w.mean, True)
    for n in (4, 6):
        class Watch(list):
            def __len__(self):
                events.append('length')
                return super().__len__()

            def __getitem__(self, i):
                events.append(i)
                return super().__getitem__(i)

        a = Watch(w.matrix(n, 3))
        events = []
        expected = w.mean(a)
        seen = events.copy()
        events.clear()
        assert g(a) == expected and events == seen and g.trace == ['original']
    a = w.matrix(6, 1)
    a[0][0] = True
    assert g(a) == w.mean(a) and g.trace == ['original']
    a[0].clear()
    try:
        g(a)
    except IndexError:
        assert g.trace == ['original']
    else:
        raise AssertionError
    # Cost estimates use syntax, never fixture names.
    s = inspect.getsource(w.polynomial).replace('polynomial', 'renamed')
    h = compile_source(s)
    assert h.model.width == 2 and h.crossover == plan(w.polynomial, True).crossover
    assert plan(w.motif, True).model.width == 3


if __name__ == '__main__':
    check()
