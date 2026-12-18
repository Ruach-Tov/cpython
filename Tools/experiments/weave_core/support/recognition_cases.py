"""Deterministic source fixtures. Print a digest of the sources and exact answers."""
import hashlib
import json
from textwrap import indent

import workloads as w

# (summand, bound, exponent). Last three families reserved for evaluation.
FAMILIES = {
    'assignment': ('a[i][p[i]]', 'n', 1),
    'second': ('a[i][p[i]]', 'n', 2),
    'transpose': ('a[p[i]][i]', 'n', 1),
    'treatment': ('a[0][p[i]]', 'n // 2', 2),
    'seating': ('a[p[i]][p[(i+1) % n]]', 'n', 1),
    'pool': ('max(0, a[p[i]][0])', 'n', 1),
    'weighted': ('(i+1) * a[i][p[i]]', 'n', 1),
    'interaction': ('a[i][p[i]] * a[0][p[i]]', 'n', 2),
    'distance': ('a[p[i]][p[(i+2) % n]] ** 2', 'n', 1),
}


def cases():
    for family, (term, bound, power) in FAMILIES.items():
        expr = f'sum({term} for i in range({bound}))'
        score = 'score' if power == 1 else 'score ** 2'
        base = f"""def run(a):
    n = len(a)
    total = 0
    for p in permutations(range(n)):
        score = {expr}
        total += {score}
    return Fraction(total, factorial(n))
"""
        nested = base.replace('score = ' + expr,
                              f'score = 0\n        for i in range({bound}):\n            score += {term}')
        alias = base.replace('permutations(', 'orders(').replace('sum(', 'add(')
        alias = alias.replace('    n =', '    orders = permutations\n    add = sum\n    n =')
        def rename(s):
            import re
            labels = dict(a='costs', p='assignment', i='worker', n='count',
                          total='expense', score='value')
            return re.sub(r'\b\w+\b', lambda m: labels.get(m[0], m[0]), s)
        variants = [
            base, rename(base), nested, rename(nested), alias, rename(alias),
            base.replace('total += ', 'total = total + '),
            base.replace('total += ' + score, 'total = ' + score + ' + total'),
            base.replace('score = ', 'subtotal = ').replace('total += ', 'score = subtotal\n        total += '),
            nested.replace('score += ' + term, 'item = ' + term + '\n            score = score + item'),
            base.replace('factorial(n)', 'den').replace('    total =', '    den = factorial(n)\n    total ='),
            base.replace('score = ' + expr, 'score = ' + expr.replace('sum(', 'sum([')[:-1] + '])'),
        ]
        for j, source in enumerate(variants):
            yield family, j, source, True

    for j, body in enumerate([
        'if p[0] < p[1]:\n    total += a[0][p[0]]',
        'total += a[0][p[0]]\nif p[0] == 0:\n    break',
        'total = total * 2 + a[0][p[0]]',
        'total += total + a[0][p[0]]',
        'total += sum(a[i][p[i]] for i in range(n) if i != 1)',
        'total += sum(a[i][p[i]] for i in range(n))\na[0][0] += 1',
        'a[0].reverse()\ntotal += a[0][p[0]]',
        'total += abs(a[0][p[0]])',
        'total += a[0][p[0]]\ncontinue',
        'score = 0\nfor i in range(n):\n    score -= a[i][p[i]]\ntotal += score',
        'score = 0\nfor i in range(n):\n    score += a[i][p[i]]\ntotal += score + i',
        'score = 0\nfor i in range(n):\n    score += a[i][p[i]]\nelse:\n    score += 7\ntotal += score',
        'total += (lambda x: x)(a[0][p[0]])',
        'total += sum(a[i][p[i]] for i in range(n))\nreturn total',
        'total += a[0][p[0]] if p[0] else 0',
        'total += a[0][p[0]]\np = p[::-1]',
    ]):
        yield 'control', j, 'def run(a):\n    n = len(a)\n    total = 0\n    for p in permutations(range(n)):\n' + indent(body, '        ') + '\n    return Fraction(total, factorial(n))\n', False
    for j, (old, new) in enumerate([
        ('factorial(n)', 'factorial(n) + 1'), ('range(n)):', 'range(n), 2):'),
        ('range(n)):', 'range(n-1)):'), ('total = 0', 'total = 1'),
        ('permutations(range(n))', '[tuple(range(n))]'),
        ('n = len(a)', 'n = len(a) - 1'),
        ('total = 0', 'sum = max\n    total = 0'),
        ('total = 0', 'permutations = reversed\n    total = 0'),
    ], 16):
        yield 'control', j, base.replace(old, new), False


def reference(source):
    ns = vars(w).copy()
    exec(source, ns)
    return ns['run']


def observe(fn, n, seed):
    a = w.matrix(n, seed)
    try:
        v = fn(a)
    except Exception as e:
        return type(e).__name__, str(e), a
    return type(v).__name__, str(v), a


if __name__ == '__main__':
    rows = list(cases())
    print(hashlib.sha256(json.dumps(rows).encode()).hexdigest())
    answers = [[observe(reference(s), n, 101) for n in (3, 5)] for _, _, s, _ in rows]
    print(hashlib.sha256(json.dumps(answers).encode()).hexdigest())
