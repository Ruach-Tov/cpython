"""Differential tests for the pairwise recognizer and both real CLI modes."""
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest


def run(source, mode):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'test.py'
        path.write_text(source)
        args = ['-X', 'weave=' + mode] if mode else []
        return subprocess.run([sys.executable, '-I', '-S', *args, path],
                              text=True, capture_output=True, check=True)


def definition(expr, fn='f'):
    return f'def {fn}(xs):\n    return sum({expr} for x in xs for y in xs)\n'


class Moments(unittest.TestCase):
    def compare(self, source):
        plain = run(source, None)
        quiet = run(source, 'on')
        explain = run(source, 'explain')
        self.assertEqual(plain.stdout, quiet.stdout)
        self.assertEqual(plain.stdout, explain.stdout)
        self.assertEqual(quiet.stderr, '')
        return explain.stderr

    def test_random(self):
        rng = random.Random(719)
        blocks = []
        for index in range(60):
            k, b = rng.randint(-7, 7), rng.randint(-10, 10)
            i = rng.randrange(7)
            j = rng.randrange(7-i)
            expr = f'({k}*x + y + {b})**{i} * (x-y)**{j}'
            blocks.append(definition(expr))
            blocks.append("""
for xs in (list(range(256)), (2**135, -2**141, -1, 0)*9, [0]*32, [], [1]):
    print(f(xs))
""")
        log = self.compare('\n'.join(blocks))
        self.assertEqual(log.count('reduced |'), 180)

    def test_bindings_and_types(self):
        log = self.compare(definition('(x-y)**3') + """
xs = list(range(256))
print(f(xs))
print(f([True, False]*20))
print(f([1e16, 1., -1e16, 0.25]*10))
class Sub(list):
    def __iter__(self):
        print('iteration')
        return super().__iter__()
class Num(int):
    def __sub__(self, y):
        print('subtract')
        return 2
print(f(Sub(range(32))))
print(f([Num(1)] + [2]*31))
original = sum
sum = lambda g: 333
print(f(xs))
sum = original
print(f(xs))
""")
        self.assertIn('combine symmetric terms -> 0', log)
        self.assertIn('changed sum binding', log)
        self.assertEqual(log.count('reduced |'), 2)

    def test_ineligible(self):
        for expr in ('x//(y+1)', '(x-y)**7', 'abs(x-y)', 'x**True', 'x**y',
                     'int(x==y)', 'x + 0.0', 'x if x else y'):
            log = self.compare(definition(expr) + 'print(f([1, 2]*128))')
            self.assertNotIn('reduced |', log)
        log = self.compare("""
def f(xs):
    return sum(x*y for x in xs for y in xs if x < y)
def g(xs):
    return sum(x*y for x in xs for y in reversed(xs))
def h(xs):
    total = 0
    for x in xs:
        for y in xs:
            total += x*y
            xs[0] += 1
    return total
xs = list(range(256))
print(f(xs), g(xs), h(xs), xs[0])
""")
        self.assertNotIn('reduced |', log)

    def test_lazy(self):
        source = definition('(x-y)**2') + """
import sys
for i in range(3):
    assert f([2]*128) == 0
assert '_weave' not in sys.modules
assert f([1,2]*64) == 8192
assert '_weave.moments' in sys.modules
assert '_weave.compiler' not in sys.modules
assert f([3]*32) == 0
"""
        self.assertEqual(run(source, 'on').stderr, '')

    def test_explanation(self):
        log = self.compare(definition('(x-y)**2') + 'print(f(list(range(512))))')
        self.assertIn('2 * M0 * M2 - 2 * M1**2', log)
        self.assertIn('262,144 pairs', log)


if __name__ == '__main__':
    unittest.main()
