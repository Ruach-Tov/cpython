"""Differential checks for terminal demand and the two native scan schedules."""
from random import Random
from unittest import TestCase, main

from _prefix import scan
from final_power import Decline, Final, compile_final
import final_cases as suite
import loop_cases as loops
from matrix_scan import Plan, recognize


def index(n):
    a = 0
    for i in range(n):
        a += i
    return a


def nonlinear(n):
    a = 2
    for _ in range(n):
        a *= a
    return a


def callback(n):
    a = 0
    for _ in range(n):
        print(a)
        a += 1
    return a


class Check(TestCase):
    def test_frozen(self):
        for fn in suite.kernels:
            plan = compile_final(fn)
            for n in suite.sizes:
                self.assertTrue(plan.power(n) == fn(n), (fn.__name__, n))
            for n in range(130):
                self.assertEqual(plan.power(n), fn(n))
            self.assertRaises(Decline, plan.power, True)

    def test_guards(self):
        for fn in (suite.history, suite.rounded, callback, nonlinear, index):
            self.assertRaises(Decline, compile_final, fn)

    def test_powers(self):
        rng = Random(17)
        for size in range(1, 5):
            def vector():
                return tuple(rng.randint(-5, 5) for _ in range(size))
            for _ in range(50):
                matrix = tuple(vector() for _ in range(size))
                state = vector()
                p = Final(matrix, state, vector())
                for n in range(35):
                    self.assertEqual(p.power(n), sum(map(int.__mul__, state, p.projection)))
                    state = tuple(sum(map(int.__mul__, row, state)) for row in matrix)

    def test_native(self):
        for _, fn, args in loops.cases():
            if fn in (loops.fibonacci, loops.pid):
                _, data, p = recognize(fn, args)
                for tree in (False, True):
                    self.assertEqual(scan(p.rows, p.initial, data, tree), fn(*args))
        rng = Random(92)
        for n in range(129):
            rows = tuple(tuple(rng.randint(-3, 3) for _ in range(4)) for _ in range(3))
            initial = (-2**200, 2**155)
            samples = tuple(rng.randrange(-2**70, 2**70) for _ in range(n))
            expected = Plan(rows, initial, True).bind()(samples)
            for tree in (False, True):
                self.assertEqual(scan(rows, initial, samples, tree), expected)
                for bad in (None, True, (1, False), (1.5,), []):
                    self.assertRaises(TypeError, scan, rows, initial, bad, tree)
                self.assertRaises(TypeError, scan, rows[:2], initial, samples, tree)
                self.assertRaises(TypeError, scan, rows, (1,), samples, tree)


if __name__ == '__main__':
    main()
