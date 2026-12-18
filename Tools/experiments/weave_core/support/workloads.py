"""Synthetic exact permutation statistics. Rows and columns start at zero."""
from fractions import Fraction
from itertools import permutations
from math import factorial


def mean(a):
    n = len(a)
    total = 0
    for p in permutations(range(n)):
        total += sum(a[i][p[i]] for i in range(n))
    return Fraction(total, factorial(n))


def variance(a):
    n = len(a)
    first = second = 0
    for p in permutations(range(n)):
        cost = sum(a[i][p[i]] for i in range(n))
        first += cost
        second += cost ** 2
    return Fraction(second, factorial(n)) - Fraction(first, factorial(n)) ** 2


def portfolio(a):
    n = len(a)
    cross = 0
    for p in permutations(range(n)):
        cross += sum(a[i][p[i]] for i in range(n)) * sum(a[p[j]][j] for j in range(n))
    return Fraction(cross, factorial(n))


def tournament(a):
    n = len(a)
    total = 0
    for p in permutations(range(n)):
        total += sum(a[p[i]][p[j]] for i in range(n) for j in range(i))
    return Fraction(total, factorial(n))


def polynomial(a):
    n = len(a)
    total = 0
    for p in permutations(range(n)):
        total += a[0][p[0]] ** 2 * a[1][p[1]] + a[2][p[2]]
    return Fraction(total, factorial(n))


def seating(a):
    n = len(a)
    total = 0
    for p in permutations(range(n)):
        total += sum(a[p[i]][p[(i + 1) % n]] for i in range(n))
    return Fraction(total, factorial(n))


def treatment(a):
    n = len(a)
    total = 0
    for p in permutations(range(n)):
        total += sum(a[0][p[i]] for i in range(n // 2)) ** 2
    return Fraction(total, factorial(n))


def motif(a):
    n = len(a)
    total = 0
    for p in permutations(range(n)):
        total += a[p[0]][p[1]] * a[p[1]][p[2]] * a[p[2]][p[0]]
    return Fraction(total, factorial(n))


def pooling(a):
    n = len(a)
    total = 0
    for p in permutations(range(n)):
        total += sum(max(0, a[p[i]][0]) for i in range(n))
    return Fraction(total, factorial(n))


def asymmetric(a):
    n = len(a)
    total = 0
    for p in permutations(range(n)):
        if p[0] < p[1]:
            total += a[0][p[0]]
    return Fraction(total, factorial(n))


DEVELOP = (mean, variance, portfolio, tournament, polynomial)
HELD = (seating, treatment, motif, pooling)
CONTROL = (asymmetric,)


def matrix(n, seed):
    from random import Random
    rng = Random(seed)
    return [[rng.randint(-50, 50) for _ in range(n)] for _ in range(n)]
