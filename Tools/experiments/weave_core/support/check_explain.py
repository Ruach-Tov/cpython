"""Exercise the actual command line, including the 132 frozen script forms."""
from pathlib import Path
import subprocess
import sys
import tempfile
from textwrap import dedent
import unittest

from recognition_cases import cases


SCRIPT = Path(__file__).with_name('accountant.py').read_text()
HEADER = SCRIPT.split("if __name__")[0]


def run(path, *options):
    return subprocess.run([sys.executable, *options, str(path)], capture_output=True,
                          text=True, timeout=45)


class ExplainTests(unittest.TestCase):
    def compare(self, source, *, flags=(), status=0):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, 'accountant.py')
            p.write_text(source, encoding='utf-8')
            baseline = run(p, *flags)
            report = run(p, *flags, '-X', 'weave=explain')
            self.assertEqual(baseline.returncode, status, baseline.stderr)
            self.assertEqual(report.returncode, status, report.stderr)
            self.assertEqual(report.stdout, baseline.stdout)
            self.assertNotIn('[weave]', baseline.stderr)
            self.assertIn('[weave]', report.stderr)
            return report.stderr

    def test_plain_and_isolated(self):
        for flags in ((), ('-I', '-S'), ('-O', '-B')):
            log = self.compare(SCRIPT, flags=flags)
            self.assertIn('accountant.py:6 expected_cost', log)
            self.assertIn('40,320 permutations', log)
            self.assertIn('8 equally likely images', log)

    def test_fallback_and_rebinding(self):
        log = self.compare(HEADER + dedent("""
            import inspect
            print(inspect.signature(expected_cost))
            a = [list(range(5)) for _ in range(5)]
            print(expected_cost(costs=a))
            print(expected_cost([[5]]))
            class Watch(list):
                def __getitem__(self, i):
                    print(i, end='')
                    return super().__getitem__(i)
            print(expected_cost(Watch(a)))
            a[0][0] = 1.25
            print(expected_cost(a))
            a[0][0] = 0
            real = permutations
            permutations = lambda r: [tuple(r)]
            print(expected_cost(a))
            permutations = real
            print(expected_cost(a))
            sum = lambda items: 13
            print(expected_cost(a))
        """))
        self.assertEqual(log.count('reduced |'), 2)
        self.assertEqual(log.count('input guard'), 2)
        self.assertIn('direct enumeration', log)
        self.assertIn('binding permutations', log)
        self.assertIn('binding sum', log)

    def test_no_duplicate_execution(self):
        log = self.compare("""
from itertools import permutations
print("start")
def mark(fn):
    print("decorated")
    return fn
@mark
def decorated(a):
    return list(permutations(a))
print(decorated([1, 2]))
""")
        self.assertIn('unsupported permutation function', log)
        self.assertIn('no top-level', self.compare("print('hello')"))

    def test_bad_shape(self):
        log = self.compare(HEADER + 'expected_cost([[]] * 6)\n', status=1)
        self.assertIn('IndexError', log)

    def test_frozen_functions(self):
        # Execute every spelling as a normal script function. No compiler API.
        blocks = ['from fractions import Fraction', 'from itertools import permutations',
                  'from math import factorial']
        for family, j, source, positive in cases():
            blocks.extend([source, dedent("""
                a = [[3*i-j for i in range(7)] for j in range(7)]
                try:
                    print(run(a))
                except Exception as e:
                    print(type(e).__name__, str(e))
                print(a)
            """)])
        log = self.compare('\n'.join(blocks))
        self.assertEqual(log.count('reduced |'), 108)
        self.assertEqual(log.count('unsupported permutation function'), 23)
        # One negative control has a literal replacement for the entire iterator.

    def test_no_symbolic_imports(self):
        # Direct integer averaging should need neither AST formatting nor
        # the general rational arithmetic backend, even in explain mode.
        self.compare(HEADER + dedent("""
            import sys
            before = set(sys.modules)
            for n in (5, 6, 7):
                for scale in (1, -(2**70), 10**160):
                    a = tuple(tuple(scale * (i*i - j) + (i == j == 0)
                                    for i in range(n)) for j in range(n))
                    print(expected_cost(a).hex())
            assert '_weave.runtime' not in sys.modules
            assert not (set(sys.modules) - before) & {'fractions', '_colorize'}
        """), flags=('-I', '-S'))
        self.compare(HEADER + """
import sys
print(sorted(set(sys.modules) & {'fractions', '_ast_unparse', '_colorize',
                                 '_weave.runtime', 'dataclasses'}))
""", flags=('-I', '-S'))

    def test_nearby_expressions(self):
        for expr in ('costs[0][assignment[worker]]',
                     'costs[worker][assignment[0]]',
                     'costs[worker][assignment[worker]] ** 2'):
            program = HEADER.replace('costs[worker][assignment[worker]]', expr)
            self.compare(program + """
a = [[i*i + 3*j for i in range(6)] for j in range(6)]
print(expected_cost(a))
""")
        self.compare(HEADER.replace('for worker in range(employees)',
                                    'for worker in range(3)') + """
a = [[i*i + 3*j for i in range(6)] for j in range(6)]
print(expected_cost(a))
""")

    def test_other_modes(self):
        for mode in ('off', 'exact', 'preserve'):
            r = run(Path(__file__).with_name('accountant.py'), '-X', 'weave='+mode)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout, 'Average assignment cost: $863.00\n')
            self.assertNotIn('[weave]', r.stderr)


if __name__ == '__main__':
    unittest.main()
