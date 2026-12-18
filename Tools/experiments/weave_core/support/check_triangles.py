"""Exercise triangular reductions through real main scripts."""
import random
import unittest

from check_moments import run


def definition(expr, name='f'):
    return (f'def {name}(xs):\n'
            f'    return sum({expr} for i in range(len(xs)) for j in range(i))\n')


class Triangles(unittest.TestCase):
    def compare(self, script):
        plain = run(script, None)
        quiet = run(script, 'on')
        explain = run(script, 'explain')
        self.assertEqual(plain.stdout, quiet.stdout)
        self.assertEqual(plain.stdout, explain.stdout)
        self.assertEqual(quiet.stderr, '')
        return explain.stderr

    def test_polynomials(self):
        rng = random.Random(231)
        script = ''
        for k in range(48):
            a, b, c = rng.sample(range(-7, 8), 3)
            d = k % 7
            term = f'({a}*xs[i]+{b}*xs[j]+{c})**{d}'
            if k % 2:
                term += f'+({b}*xs[i]+{a}*xs[j]+{c})**{d}'
            script += definition(term, f'f{k}')
            script += f'''for v in (list(range(256)), (0, -1, 2**145, -2**131)*9,
          [2]*32, [], [7], list(range(31))):
    print(f{k}(v))
'''
        log = self.compare(script)
        self.assertEqual(log.count('reduced |'), 48*3)

    def test_order(self):
        script = definition('(xs[i]-xs[j])**3') + '''
xs = list(range(256))
assert f(xs) == -f(xs[::-1]) != 0
print(f(xs))
'''
        self.assertIn('order matters', self.compare(script))

    def test_diagonal(self):
        log = self.compare(definition('xs[i]*xs[j]+1') + '''
xs = [3]*256
assert f(xs) == 10*256*255//2
''')
        self.assertIn('Remove the diagonal', log)

    def test_guards(self):
        script = definition('xs[i]-xs[j]') + '''
xs = list(range(256))
print(f(xs))
range = lambda n: (0,)
print(f(xs))
del range
len = lambda v: 7
print(f(xs))
del len
sum = lambda g: 999
print(f(xs))
del sum
class Items(list):
    def __getitem__(self, i):
        return i**2
class Number(int):
    def __sub__(self, other):
        return 77
print(f(Items(xs)), f([Number(1)]*256))
'''
        log = self.compare(script)
        self.assertEqual(log.count('reduced |'), 1)
        for key in ('range', 'len', 'sum'):
            self.assertIn(f'changed {key} binding', log)

    def test_near_misses(self):
        script = ''
        for k, expr in enumerate(('xs[i+1-1]', 'xs[-j]', 'xs[j]**7', 'i+j')):
            script += definition(expr, f'f{k}') + f'print(f{k}(list(range(256))))\n'
        self.assertNotIn('reduced |', self.compare(script))


if __name__ == '__main__':
    unittest.main()
