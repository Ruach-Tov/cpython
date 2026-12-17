"""Differential tests on alternative forms, unbounded integers and declines."""
from fractions import Fraction
from random import Random
from unittest import TestCase
from inspect_loops import analyze, Decline
from loop_cases import moving_average, cases
from freeze_loops import reference


def expanded(x, samples, weight):
    results = []
    for item in samples:
        remainder = 1 - weight
        x = round(item * weight + x * remainder)
        results.append(x)
    return results


def offset(x, samples, scale):
    out = []
    for s in samples:
        x = round(2 + s - scale * x)
        out.append(x)
    return out


def nonlinear(x, samples, scale):
    out = []
    for s in samples:
        x = round(s * x + scale)
        out.append(x)
    return out


def run():
    raises = TestCase().assertRaises
    match = {}
    for _, fn, args in cases():
        try:
            plan, state, inputs = analyze(fn, args)
        except Decline:
            continue
        result = list(plan.states(state, inputs))
        assert result == reference(fn, args)
        match[fn.__name__] = len(result)
    assert set(match) == {'mortgage', 'savings', 'population', 'cooling', 'moving_average'}
    assert sum(match.values()) == 1824
    rng = Random(4321)
    total = 0
    for weight in (Fraction(0), Fraction(1), Fraction(1, 8), Fraction(1, 2),
                   Fraction(-2, 7), Fraction(5, 3)):
        bound = [analyze(fn, (0, (), weight))[0] for fn in (moving_average, expanded, offset)]
        assert bound[0].coefficients == bound[1].coefficients
        for data in ((), (-3, 2, 1, -1), (0,)*100, (10**80, -10**80)*10,
                     tuple(rng.randrange(-1000, 1000) for _ in range(1024))):
            for start in (-1, 0, 57):
                args = start, data, weight
                expected = reference(moving_average, args)
                assert list(bound[0].states(start, data)) == expected
                assert list(bound[1].states(start, data)) == expected
                assert list(bound[2].states(start, data)) == offset(*args)
                total += 3 * len(data)
    class Special(int):
        pass
    for data in ([1], iter([1]), (True,), (1.0,), (Special(1),)):
        with raises(Decline):
            analyze(moving_average, (0, data, Fraction(1, 2)))
        with raises(Decline):
            list(bound[0].states(0, data))
    with raises(Decline):
        analyze(nonlinear, (1, (1, 2), 1))
    print(total, 'additional step comparisons passed')


if __name__ == '__main__':
    run()
