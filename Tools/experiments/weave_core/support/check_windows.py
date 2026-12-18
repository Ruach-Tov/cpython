"""Main-script differential tests for rolling windows."""
import unittest

from check_moments import run


FILTER = """
def f(xs, w):
    return [sum(xs[i-w:i])/w for i in range(w, len(xs)+1)]
"""


class Windows(unittest.TestCase):
    def compare(self, script):
        plain = run(script, None)
        quiet = run(script, 'on')
        explain = run(script, 'explain')
        self.assertEqual(plain.stdout, quiet.stdout)
        self.assertEqual(plain.stdout, explain.stdout)
        self.assertEqual(quiet.stderr, '')
        return explain.stderr

    def test_boundaries(self):
        for op in ('', '/w', '//w'):
            log = self.compare(FILTER.replace('/w', op) + '''
import random
r = random.Random(641)
xs = tuple(r.randrange(-2**130, 2**130) for _ in range(2048))
for w in (512, 16, 15, 4, 3, 1, True, 0, -3, 2016, 2017, 2048, 2049, 2**110, 2.5):
    try:
        print(f(w=w, xs=xs))
    except Exception as e:
        print(type(e), str(e))
print(f([], 4), f([1], 4))
''')
            self.assertEqual(log.count('reduced |'), 3)

    def test_bindings(self):
        log = self.compare(FILTER + '''
xs = list(range(2048))
print(f(xs, 512))
len = lambda v: 520
print(f(xs, 512))
del len
range = lambda a,b: [a]
print(f(xs, 512))
del range
sum = lambda v: 3
print(f(xs, 512))
''')
        self.assertEqual(log.count('reduced |'), 1)
        for key in ('range','len','sum'):
            self.assertIn(f'changed {key} binding', log)

    def test_types(self):
        log = self.compare(FILTER + '''
class Seq(list):
    def __getitem__(self, i):
        return [17]
class Width(int):
    def __rtruediv__(self, other):
        return 17
class Value(int):
    def __radd__(self, other):
        return 123
xs = [1]*2048
print(f(xs,512), f(Seq(xs),512), f(xs,Width(512)))
for value in (1.5, True, Value(3), 10**400):
    xs[-1] = value
    try:
        print(f(xs,512))
    except OverflowError as e:
        print(str(e))
''')
        self.assertEqual(log.count('reduced |'), 1)

    def test_rejected(self):
        for pattern in ('xs[i-w+1:i]', 'xs[i-w:i:2]', 'xs[i-w:-1]'):
            log = self.compare(FILTER.replace('xs[i-w:i]',pattern) +
                               'print(f(list(range(2048)),512))')
            self.assertNotIn('reduced |', log)

    def test_lazy(self):
        proc = run(FILTER + '''
import sys
xs = [1]*2048
f(xs, 1)
f(xs, 2048)
assert '_weave.windows' not in sys.modules
f(xs, 512)
assert '_weave.windows' in sys.modules
''', 'on')
        self.assertFalse(proc.stderr)


if __name__ == '__main__':
    unittest.main()
