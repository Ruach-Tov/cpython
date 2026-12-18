"""Differential CLI tests including cached plans, guards and rounding."""
from pathlib import Path
import random
import unittest

from check_moments import run

BASE = Path(__file__).with_name('rolling_cases.py').read_text().split('def sample(')[0]


class Rolling(unittest.TestCase):
    def compare(self, script):
        plain = run(script, None)
        quiet = run(script, 'on')
        explain = run(script, 'explain')
        self.assertEqual(plain.stdout, quiet.stdout)
        self.assertEqual(plain.stdout, explain.stdout)
        self.assertFalse(quiet.stderr)
        return explain.stderr

    def test_generator_cost(self):
        proc = run(BASE + """
import sys
xs = list(range(2048))
variance(xs, 16)
assert '_weave.rolling' not in sys.modules
covariance(xs, xs, 256)
assert '_weave.rolling' in sys.modules
""", 'on')
        self.assertFalse(proc.stderr)

    def test_rounding(self):
        log = self.compare(BASE + '''
xs = [10**12, 10**12+1]*1024
for w in (1024, 16):
    assert variance(xs, w) == [0.25]*(2049-w)
    assert raw_variance(xs, w) == [0.0]*(2049-w)
    assert covariance(xs=xs, ys=xs[::-1], w=w) == [-0.25]*(2049-w)
''')
        self.assertEqual(log.count('reduced |'), 6)

    def test_random(self):
        rng = random.Random(325)
        script = '''
xs = tuple((i*i % 17 - 9) << 72 for i in range(2048))
ys = [((i*13) % 23 - 4) for i in range(2048)]
'''
        for k in range(10):
            a,b,c = rng.sample(range(-6,7), 3)
            script += f'''
def f{k}(xs, ys, w):
    return [sum(({a}*x+{b}*y+{c})**{k%6+1} for x,y in zip(xs[i-w:i],ys[i-w:i]))
            + sum(xs[i-w:i])**2 - sum(xs[i-w:i]) for i in range(w,len(xs))]
for width in (1024, 16, 15):
    print(f{k}(xs,ys,width))
'''
        self.assertEqual(self.compare(script).count('reduced |'), 20)

    def test_runtime_guards(self):
        log = self.compare(BASE + '''
class Samples(list):
    def __getitem__(self, part):
        return [7, 11]
class Special(int):
    def __mul__(self, other):
        return 123
xs = list(range(2048))
for ys in (xs, xs[:-1], Samples(xs), xs[:-1]+[Special(9)], xs[:-1]+[True]):
    print(covariance(xs, ys, 1024)[-1])
zip = lambda *args: ((3,7),)
print(covariance(xs,xs,1024)[0])
del zip
sum = lambda it: 5
print(variance(xs,1024)[0])
''')
        self.assertEqual(log.count('reduced |'), 1)
        self.assertIn('changed zip binding', log)
        self.assertIn('changed sum binding', log)

    def test_replay(self):
        self.compare(BASE + '''
for xs,w in (([10**500,0]*1024,1024), ([1]*2048,0), ([],16), ([1]*48,16)):
    try:
        print(variance(xs,w))
    except ArithmeticError as e:
        print(type(e), str(e))
''')

    def test_misaligned(self):
        for alt in ('ys[i-w+1:i]', 'ys[i-w:i:2]', 'ys[i-w:i-1]'):
            script = BASE.replace('ys[i-w:i]', alt) + '''
xs = list(range(2048))
print(covariance(xs, xs, 1024)[0])
'''
            self.assertNotIn('reduced |', self.compare(script))

    def test_unsupported(self):
        script = '''
def f(xs,w):
    return [sum(abs(x) for x in xs[i-w:i]) for i in range(w,len(xs)+1)]
def g(xs,w):
    return [sum(x**7 for x in xs[i-w:i]) for i in range(w,len(xs)+1)]
def h(xs,w):
    return [sum(x*w for x in xs[i-w:i]) for i in range(w,len(xs)+1)]
for fn in (f,g,h):
    print(fn(list(range(2048)),1024)[0])
'''
        self.assertNotIn('reduced |', self.compare(script))


if __name__ == '__main__':
    unittest.main()
