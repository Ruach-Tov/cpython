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
            quiet = run(p, *flags, '-X', 'weave=on')
            self.assertEqual(quiet.returncode, status, quiet.stderr)
            self.assertEqual(quiet.stdout, baseline.stdout)
            self.assertNotIn('[weave]', quiet.stderr)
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

    def test_native_skip(self):
        source = """
import sys
def total(values):
    n = len(values)
    result = 0
    for i in range(n):
        result += values[i]
    return result
print(total([3, 4]))
print(sorted(name for name in sys.modules
             if name in ('ast', '_ast') or name.startswith('_weave')))
"""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, 'ordinary.py')
            path.write_text(source)
            proc = run(path, '-I', '-S', '-X', 'weave=on')
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout, '7\n[]\n')
            self.assertEqual(proc.stderr, '')

    def test_quiet_recognition(self):
        alias = HEADER.replace('    employees =', '    f = permutations\n'
                              '    g = f\n    employees =').replace('in permutations(', 'in g(')
        normalized = HEADER.replace('in permutations(', 'in ｐermutations(')
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, 'case.py')
            for header in (HEADER, alias, normalized):
                path.write_text(header + """
import sys
assert '_@weave:6' in globals()
assert 'collections' not in sys.modules
assert expected_cost([[1] * 8 for _ in range(8)]) == 8.0
assert '_weave.runtime' not in sys.modules
""", encoding='utf-8')
                proc = run(path, '-I', '-S', '-X', 'weave=on')
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual((proc.stdout, proc.stderr), ('', ''))

    def test_gate_in_isolation(self):
        # Combining all spellings in one file can hide a false negative
        # because a single match enables recognition of the entire module.
        imports = ('from fractions import Fraction\nfrom math import factorial\n'
                   'from itertools import permutations\n')
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, 'candidate.py')
            for family, j, source, positive in cases():
                with self.subTest(family=family, variant=j):
                    path.write_text(imports + source + """
try:
    run([[1]*7]*7)
except Exception:
    pass  # Some negative controls deliberately fail in the original loop.
print(any('plan' in v.__self__ for k, v in globals().items()
          if k.startswith('_@weave:')))
""")
                    proc = run(path, '-I', '-S', '-X', 'weave=on')
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    self.assertEqual(proc.stdout.strip(), str(positive))
                    self.assertEqual(proc.stderr, '')

    def quiet(self, source):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, 'case.py')
            if isinstance(source, bytes):
                path.write_bytes(source)
            else:
                path.write_text(source, encoding='utf-8')
            proc = run(path, '-I', '-S', '-X', 'weave=on')
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual((proc.stdout, proc.stderr), ('', ''))

    def test_transitions(self):
        self.quiet(HEADER + """
import sys
state = globals()['_@weave:6'].__self__
assert 'source' in state and 'ast' not in sys.modules
assert '_weave' not in sys.modules
class Watch(list):
    def __len__(self):
        calls.append(1)
        return super().__len__()
calls = []
assert expected_cost(Watch([[1]*4]*4)) == 4
assert len(calls) == 1
for _ in range(100):
    assert expected_cost([[1]*4]*4) == 4
assert '_weave' not in sys.modules
assert expected_cost([[1]*8]*8) == 8
assert set(state) == {'plan'}
plan = state['plan']
assert expected_cost([[2]*8]*8) == 16
assert state['plan'] is plan
real = permutations
permutations = lambda r: [tuple(r)]
assert expected_cost([[1]*8]*8) == 8 / factorial(8)
permutations = real
assert expected_cost([[3]*8]*8) == 24
assert expected_cost([[2]*2]*2) == 4
""")

    def test_accumulated_work(self):
        for n, count in ((5, 42), (6, 7)):
            self.quiet(HEADER + f"""
import sys
a = [[2]*{n}]*{n}
for _ in range({count}-1):
    assert expected_cost(a) == {2*n}
assert '_weave' not in sys.modules
assert expected_cost(a) == {2*n}
assert 'plan' in globals()['_@weave:6'].__self__
""")

    def test_source_lifetime(self):
        # The tokenizer already converted the input to UTF-8.
        program = '# coding: latin-1\n' + HEADER.replace('expense', 'dépense') + """
import os
os.unlink(__file__)
assert expected_cost([[1]*8]*8) == 8
assert 'plan' in globals()['_@weave:7'].__self__
"""
        self.quiet(program.replace('\n', '\r\n').encode('latin-1'))

    def test_recursive_specialization(self):
        self.quiet(HEADER + """
import _weave.explain as backend
compile_once = backend.specialize
calls = []
def again(source):
    calls.append(1)
    assert expected_cost([[1]*7]*7) == 7
    return compile_once(source)
backend.specialize = again
assert expected_cost([[2]*8]*8) == 16
assert expected_cost([[3]*8]*8) == 24
assert calls == [1]
""")

    def test_large_source(self):
        # Cross the tokenizer snapshot limit in a multiline expression.
        self.quiet(HEADER + 'text = (\n' + '    "xy"\n' * 9000 + ')' + """
import sys
state = globals()['_@weave:6'].__self__
assert not isinstance(state['source'], str)
assert '_weave' not in sys.modules
assert len(text) == 18000
assert expected_cost([[1]*8]*8) == 8
assert set(state) == {'plan'}
""")

    def test_two_definitions(self):
        self.quiet(HEADER + HEADER[HEADER.index('def '):].replace('expected_cost', 'other') + """
states = [v.__self__ for k, v in globals().items() if k.startswith('_@weave:')]
assert len(states) == 2
assert expected_cost([[1]*8]*8) == 8
assert 'plan' in states[0] and 'source' in states[1]
assert other([[2]*8]*8) == 16
assert 'plan' in states[1]
""")

    def test_changed_module_before_first_call(self):
        self.quiet(HEADER + """
import itertools
itertools.permutations = permutations = lambda r: [tuple(r)]
assert expected_cost([[1]*7]*7) == 7 / factorial(7)
""")

    def test_missing_compiler(self):
        self.quiet(HEADER + """
import sys
sys.modules['_weave'] = None
assert expected_cost([[2]*7]*7) == 14
assert expected_cost([[3]*7]*7) == 21
assert globals()['_@weave:6'].__self__ == {}
""")

    def test_other_modes(self):
        for mode in ('off', 'exact', 'preserve'):
            r = run(Path(__file__).with_name('accountant.py'), '-X', 'weave='+mode)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout, 'Average assignment cost: $863.00\n')
            self.assertNotIn('[weave]', r.stderr)


if __name__ == '__main__':
    unittest.main()
