"""Symbolic execution for general permutation statistics."""
from dataclasses import dataclass
from fractions import Fraction
from itertools import permutations
from math import perm

from .compiler import Unsupported


@dataclass(frozen=True)
class Slot:
    index: int


@dataclass(frozen=True)
class Expr:
    op: str
    args: tuple

    def __add__(self, other):
        return Expr('+', (self, other))

    __radd__ = __add__

    def __mul__(self, other):
        return Expr('*', (self, other))

    __rmul__ = __mul__

    def __pow__(self, exponent):
        if type(exponent) is not int or exponent != 2:
            raise Unsupported
        return self * self


@dataclass(frozen=True)
class Row:
    n: int
    row: object

    def __getitem__(self, column):
        for index in (self.row, column):
            if type(index) is not Slot and not (
                    type(index) is int and 0 <= index < self.n):
                raise Unsupported
        return Expr('read', (self.row, column))


class Matrix:
    def __init__(self, n):
        self.n = n

    def __len__(self):
        return self.n

    def __getitem__(self, row):
        return Row(self.n, row)


def maximum(x, y):
    return Expr('max', (x, y))


def flatten(expr):
    """Iterative to accommodate long left-associated sums."""
    stack = [expr]
    while stack:
        x = stack.pop()
        if isinstance(x, Expr) and x.op == '+':
            stack.extend(reversed(x.args))
        elif type(x) is not int or x:
            yield x


def slots(x):
    if isinstance(x, Slot):
        return {x.index}
    if isinstance(x, Expr):
        return set().union(*(slots(v) for v in x.args))
    if type(x) is int:
        return set()
    raise Unsupported


def value(x, a, images):
    if type(x) is int:
        return x
    if isinstance(x, Slot):
        return images[x.index]
    left, right = (value(v, a, images) for v in x.args)
    if x.op == 'read':
        return a[left][right]
    if x.op == 'max':
        return max(left, right)
    if x.op == '+':
        return left + right
    if x.op == '*':
        return left * right
    raise Unsupported


def linear(expr, a):
    """Group additive terms by the sole domain position they observe."""
    rows = {}
    constant = 0
    for term in flatten(expr):
        support = slots(term)
        if len(support) > 1:
            return None
        if not support:
            constant += value(term, a, {})
            continue
        i, = support
        if i not in rows:
            rows[i] = [0] * len(a)
        for j in range(len(a)):
            rows[i][j] += value(term, a, {i: j})
    return constant, rows


def contract(left, right, n):
    """Split the product by whether the two domain positions coincide."""
    c, x = left
    d, y = right
    sx = {i: sum(row) for i, row in x.items()}
    sy = {i: sum(row) for i, row in y.items()}
    tx, ty = sum(sx.values()), sum(sy.values())
    common = x.keys() & y.keys()
    diagonal = sum(sumprod(x[i], y[i]) for i in common)
    ans = c*d + Fraction(c*ty + d*tx + diagonal, n)
    if n > 1:
        cx = [sum(col) for col in zip(*x.values())]
        cy = [sum(col) for col in zip(*y.values())]
        distinct = tx*ty - sum(sx[i]*sy[i] for i in common)
        distinct -= sumprod(cx, cy) - diagonal
        ans += Fraction(distinct, n*(n-1))
    return ans


def sumprod(a, b):
    return sum(x*y for x, y in zip(a, b))


def canonical(x, labels):
    """Rename positions in order of appearance. Uniform permutations ignore names."""
    if type(x) is int:
        return x
    if isinstance(x, Slot):
        return Slot(labels.setdefault(x.index, len(labels)))
    if isinstance(x, Expr):
        return Expr(x.op, tuple(canonical(v, labels) for v in x.args))
    raise Unsupported


def expectation(expr, a, log):
    n = len(a)
    if isinstance(expr, Expr) and expr.op == '*':
        x, y = expr.args
        left = linear(x, a)
        right = left if x is y else linear(y, a)
        if left is not None and right is not None:
            log.append('coincident/distinct contraction')
            return contract(left, right, n)
    total = Fraction()
    width = 0
    cache = {}
    for term in flatten(expr):
        labels = {}
        term = canonical(term, labels)
        if term in cache:
            total += cache[term]
            continue
        k = len(labels)
        if k > 3:
            raise Unsupported
        width = max(width, k)
        subtotal = sum(value(term, a, js)
                       for js in permutations(range(n), k))
        cache[term] = Fraction(subtotal, perm(n, k))
        total += cache[term]
    log.append(f'injective average, width {width}')
    return total
