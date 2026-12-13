"""Run with the patched interpreter, without the Weave extension."""
import dis
import gc
import importlib.machinery
import importlib.util
import marshal
from pathlib import Path
import py_compile
import os
import random
import sys
import tempfile
import unittest
import weakref


def prompt(t, r):
    return f'[turn {t:03d} | room {r:03d}] >>> '


def ops(f):
    return [x.opname for x in dis.get_instructions(f)]


class Compiler(unittest.TestCase):
    def test_tape(self):
        self.assertEqual(ops(prompt).count('WEAVE_FIELD'), 2)
        self.assertIn('BUILD_WEAVE', ops(prompt))
        self.assertIn(('[turn ', 3, ' | room ', 3, '] >>> '), prompt.__code__.co_consts)
        self.assertEqual(dis.stack_effect(dis.opmap['BUILD_WEAVE'], 2), -2)
        self.assertEqual(dis.stack_effect(dis.opmap['WEAVE_FIELD']), -1)
        self.assertEqual(marshal.loads(marshal.dumps(prompt.__code__)), prompt.__code__)

    def test_pyc(self):
        with tempfile.TemporaryDirectory() as directory:
            src = Path(directory) / 'cached.py'
            src.write_text("def show(x): return f'🐈{x:04d}!'\n")
            pyc = py_compile.compile(str(src), doraise=True)
            self.assertEqual(Path(pyc).read_bytes()[:4], importlib.util.MAGIC_NUMBER)
            src.unlink()
            loader = importlib.machinery.SourcelessFileLoader('cached', pyc)
            ns = {}
            exec(loader.get_code('cached'), ns)
            self.assertIn('BUILD_WEAVE', ops(ns['show']))
            self.assertEqual(ns['show'](-12), '🐈-012!')

    def test_differential(self):
        rng = random.Random(1731)
        values = [0, 1, -1, True, False, 2**30-1, 1-2**30, 2**30, -2**30,
                  10**90, -10**120, 2.5, 'é', '🐈', '\ud800', None]
        values.extend(rng.randrange(1-2**30, 2**30) for _ in range(1024))
        for spec in ['', 'd', '0d', '01d', '03d', '010d', '064d']:
            for pre in ['abc', 'é', '猫', '🐈']:
                fn = eval("lambda x: f'" + pre + "{x" + (':' + spec if spec else '') + "}!'")
                self.assertIn('BUILD_WEAVE', ops(fn))
                for x in values:
                    try:
                        expected = pre + format(x, spec) + '!'
                    except Exception as e:
                        with self.assertRaises(type(e)) as got:
                            fn(x)
                        self.assertEqual(got.exception.args, e.args)
                    else:
                        self.assertEqual(fn(x), expected)
                        self.assertIs(type(fn(x)), str)

    def test_order(self):
        calls = []
        scope = {}
        class Hook:
            def __format__(self, spec):
                calls.append(spec)
                scope['later'] = 9
                return 'changed'
        scope.update(first=Hook(), later=1)
        code = compile("f'{first:03d}-{later:04d}'", '<test>', 'eval')
        self.assertIn('BUILD_WEAVE', ops(code))
        self.assertEqual(eval(code, scope), 'changed-0009')
        self.assertEqual(calls, ['03d'])

    def test_raising(self):
        class Stop:
            def __format__(self, spec):
                raise RuntimeError('first')
        with self.assertRaisesRegex(RuntimeError, 'first'):
            eval("f'{first:04d}{missing}'", {'first': Stop()})

    def test_reentrant(self):
        class Number(int):
            def __format__(self, spec):
                self.calls.append(spec)
                return prompt(1, -9)
        x = Number(8)
        x.calls = []
        self.assertEqual(prompt(x, 3), '[turn [turn 001 | room -09] >>>  | room 003] >>> ')
        self.assertEqual(x.calls, ['03d'])

    def test_early_operand_reference(self):
        if sys.implementation.name != 'cpython':
            self.skipTest('CPython reference counts')
        x = int('1000000')
        class Probe:
            def __format__(self, spec):
                return str(sys.getrefcount(x))
        probe = Probe()
        def combined(value, last):
            return f'{value:04d}|{last}'
        def eager(value, last):
            return format(value, '04d') + '|' + format(last)
        before = sys.getrefcount(x)
        expected = int(eager(x, probe).split('|')[1])
        extra = int(os.environ.get('WEAVE_EXTRA_REF', '0'))
        for _ in range(1000):
            self.assertEqual(combined(x, probe), '1000000|' + str(expected + extra))
        self.assertEqual(sys.getrefcount(x), before)

    def test_held_integer_unwind(self):
        x = int('1000001')
        original = sys.getrefcount(x)
        class Stop:
            def __format__(self, spec):
                # Re-enter while the outer program owns its first operand.
                self.inner = prompt(x, x)
                raise RuntimeError
        stop = Stop()
        for _ in range(1000):
            with self.assertRaises(RuntimeError):
                prompt(x, stop)
        self.assertEqual(stop.inner, '[turn 1000001 | room 1000001] >>> ')
        self.assertEqual(sys.getrefcount(x), original)

    def test_last_owner(self):
        # The dictionary releases its operand during the next lookup.
        class Scope(dict):
            def __getitem__(self, name):
                if name == 'last':
                    del self['first']
                    gc.collect()
                    return 42
                return super().__getitem__(name)
        ns = Scope(first=int('1000002'))
        self.assertEqual(eval("f'{first:03d}/{last:03d}'", {}, ns), '1000002/042')
        self.assertNotIn('first', ns)

    def test_cleanup(self):
        class Hook:
            def __format__(self, spec):
                return 'ok'
        x = Hook()
        ref = weakref.ref(x)
        for _ in range(1000):
            with self.assertRaises(ValueError):
                prompt(x, 'bad')
        del x
        gc.collect()
        self.assertIsNone(ref())

    def test_exclusions(self):
        for fn in [lambda x: f'{x!r}!', lambda x: f'{x[0]}!',
                   lambda x: f'{x:065d}!',
                   lambda x: f'{x:.2f}!', lambda x: f'{x + 1}!',
                   lambda x: f'{x}']:
            self.assertNotIn('BUILD_WEAVE', ops(fn))

    def test_lone_padded(self):
        def show(x):
            return f'{x:04d}'
        self.assertIn('BUILD_WEAVE', ops(show))
        class Result(str):
            pass
        original = Result('value')
        class Custom:
            def __format__(self, spec):
                return original
        self.assertIs(show(Custom()), original)
        for x in (-3, 0, True, 2**80):
            self.assertEqual(show(x), format(x, '04d'))

    def test_dynamic_spec(self):
        # The outer field must still use ordinary dynamic formatting. The
        # inner width expression is itself an eligible joined string.
        def fn(x, w):
            return f'{x:{w}d}!'
        self.assertIn('FORMAT_WITH_SPEC', ops(fn))
        self.assertEqual(fn(31, 4), '  31!')

    def test_trace(self):
        events = []
        def tracer(frame, event, arg):
            if frame.f_code is prompt.__code__:
                events.append(event)
            return tracer
        old = sys.gettrace()
        try:
            sys.settrace(tracer)
            self.assertEqual(prompt(7, -2), '[turn 007 | room -02] >>> ')
        finally:
            sys.settrace(old)
        self.assertIn('return', events)


if __name__ == '__main__':
    unittest.main(verbosity=2)
