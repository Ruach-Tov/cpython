"""Compare full histories, including order-sensitive and rounding controls."""
from fractions import Fraction
from random import Random
from unittest import TestCase, main

import loop_cases as loops
from freeze_loops import reference
from matrix_scan import Decline, InputScan, lift, recognize


def sequential(n):
    a, b = 0, 1
    results = []
    for _ in range(n):
        a = b
        b = a + b
        results.append(a)
    return results


def forced(samples, k):
    a, b = -2, 3
    results = []
    for x in samples:
        a, b = b - x, k*a + x + 1
        results.append(a - b)
    return results


def nonlinear(n):
    a, b = 0, 1
    results = []
    for _ in range(n):
        a, b = b, a * b
        results.append(a)
    return results


class Check(TestCase):
    def check_plan(self, fn, args):
        run, data, plan = recognize(fn, args)
        expected = fn(*args)
        self.assertEqual(run(data), expected)
        self.assertEqual(plan.prefixes(data), expected)
        return plan

    def test_frozen(self):
        matches = steps = 0
        for _, fn, args in loops.cases():
            if fn is loops.recurrent_net:
                continue
            if fn in (loops.bubble_sort, loops.portfolio):
                self.assertRaises(Decline, recognize, fn, args)
                continue
            run, data, plan = recognize(fn, args)
            expected = reference(fn, args)
            self.assertEqual(run(data), expected)
            if fn in (loops.fibonacci, loops.pid):
                self.assertEqual(plan.prefixes(data), expected)
            else:
                self.assertIsNone(plan)
            matches += 1
            steps += len(expected)
        self.assertEqual((matches, steps), (7, 2836))

    def test_order(self):
        for n in (-1, 0, 1, 2, 3, 17, 256, 2049):
            self.check_plan(loops.fibonacci, (n,))
            self.check_plan(sequential, (n,))
        self.assertRaises(Decline, recognize, nonlinear, (5,))
        self.assertRaises(Decline, recognize, loops.fibonacci, (True,))
        self.assertRaises(Decline, recognize, loops.pid, ((1.5,), 1, 2, 3))

    def test_streams(self):
        rng = Random(722)
        for n in range(100):
            samples = tuple(rng.randrange(-10**30, 10**30) for _ in range(n))
            gains = tuple(rng.randrange(-10, 11) for _ in range(3))
            self.check_plan(loops.pid, (samples, *gains))
            self.check_plan(forced, (samples, gains[0]))
        run, _, _ = recognize(loops.pid, ((), 1, 2, 3))
        self.assertRaises(Decline, run, (1, True))

    def test_proof(self):
        samples = tuple(range(-5, 6))
        for a in range(-4, 5):
            for u in range(-4, 5):
                for b in range(-5, 6):
                    for d in range(1, 5):
                        scan = InputScan(a, u, b, d)
                        try:
                            plan = lift(scan, -3)
                        except Decline:
                            continue
                        expected = list(scan.states(-3, samples))
                        self.assertEqual(plan.bind()(samples), expected)
                        self.assertEqual(plan.prefixes(samples), expected)
        for b in (-3, -1, 1, 3):
            self.assertRaises(Decline, lift, InputScan(2, 0, b, 2), 0)
            self.assertRaises(Decline, lift, InputScan(0, 2, b, 2), 0)
            self.check_plan(loops.savings, (1, Fraction(b, 2), 1, 8))

    def test_delayed_rounding_changes_result(self):
        args = (0, (1, 1), Fraction(1, 2))
        run, data, plan = recognize(loops.moving_average, args)
        self.assertIsNone(plan)
        self.assertEqual(run(data), [0, 0])
        self.assertEqual(round(Fraction(3, 4)), 1)


if __name__ == '__main__':
    main()
