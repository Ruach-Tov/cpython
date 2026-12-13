"""Run the original semantic suite with pooled bytecode expectations."""
import dis
import marshal
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_compiler as old


def instructions(fn, name):
    return [op for op in dis.get_instructions(fn) if op.opname == name]


class Pool(old.Compiler):
    def test_tape(self):
        code = old.prompt.__code__
        for co in (code, marshal.loads(marshal.dumps(code))):
            self.assertEqual(co, code)
            self.assertFalse(instructions(co, 'LOAD_CONST'))
            a, b = instructions(co, 'WEAVE_FIELD')
            self.assertEqual(a.arg, b.arg)
            self.assertEqual(a.argval, ('03d', 3))
            self.assertEqual(dis.stack_effect(a.opcode, a.arg), 0)
            build, = instructions(co, 'BUILD_WEAVE')
            self.assertEqual(dis.stack_effect(build.opcode, build.arg), -1)
            self.assertEqual(build.arg & 15, 1)
            self.assertIs(build.argval, co.co_consts[build.arg >> 4])
            self.assertIs(build.argval[1], a.argval)
            self.assertIs(build.argval[3], a.argval)

    def test_across_expressions(self):
        def show(x):
            a = f'a{x:03d}'
            b = f'b{x:03d}'
            return a, b, f'a{x:03d}'
        self.assertEqual(show(-1), ('a-01', 'b-01', 'a-01'))
        self.assertEqual(len({i.arg for i in instructions(show, 'WEAVE_FIELD')}), 1)
        a, b, c = instructions(show, 'BUILD_WEAVE')
        self.assertEqual(a.arg, c.arg)
        self.assertNotEqual(a.arg, b.arg)

    def test_cross_scope_identity(self):
        source = """
def first(x):
    return f'{x:03d}'

def second(x):
    marker = 'prefix'
    return marker, f'other{x:03d}'
"""
        module = compile(source, '<scopes>', 'exec')
        for co in (module, marshal.loads(marshal.dumps(module))):
            ns = {}
            exec(co, ns)
            a, = instructions(ns['first'], 'WEAVE_FIELD')
            b, = instructions(ns['second'], 'WEAVE_FIELD')
            self.assertIs(a.argval, b.argval)
            self.assertNotEqual(a.arg, b.arg)
            self.assertEqual(ns['second'](5), ('prefix', 'other005'))

    def test_spelling_and_effects(self):
        calls = []
        class Hook:
            def __format__(self, spec):
                calls.append(spec)
                return str(len(calls))
        def show(x):
            return f'{x:03d}{x:03d}{x:003d}{x:d}{x}'
        self.assertEqual(show(Hook()), '12345')
        self.assertEqual(calls, ['03d', '03d', '003d', 'd', ''])
        self.assertEqual(len({i.arg for i in instructions(show, 'WEAVE_FIELD')}), 4)

    def test_compaction_and_extensions(self):
        for n in (0, 15, 300):
            src = "def fn(x):\n    if False: x = 'discarded'\n"
            src += ''.join("    v = 'k%d'\n" % i for i in range(n))
            src += "    return f'a{x:03d}b{x:03d}'"
            ns = {}
            exec(src, ns)
            fn = ns['fn']
            self.assertNotIn('discarded', fn.__code__.co_consts)
            self.assertEqual(fn(-4), 'a-04b-04')
            a, b = instructions(fn, 'WEAVE_FIELD')
            self.assertEqual(a.arg, b.arg)
            build, = instructions(fn, 'BUILD_WEAVE')
            self.assertIs(build.argval[1], a.argval)
            if n == 300:
                self.assertGreater(a.arg, 255)
                self.assertGreater(build.arg, 4095)

    def test_all_counts(self):
        for n in range(1, 17):
            fn = eval("lambda x: f'" + '{x:03d}' * n + "'")
            self.assertEqual(fn(7), '007' * n)
            build, = instructions(fn, 'BUILD_WEAVE')
            self.assertEqual(build.arg & 15, n - 1)
            self.assertEqual(dis.stack_effect(build.opcode, build.arg), 1 - n)
            self.assertEqual(fn.__code__.co_stacksize, n)


if __name__ == '__main__':
    os.environ['WEAVE_EXTRA_REF'] = '1'
    unittest.main(verbosity=2)
