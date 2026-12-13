"""Exercise general subscription, guarded fusion and lookup reuse."""
import dis
import gc
import marshal
import os
from pathlib import Path
import sys
import unittest
import weakref

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_pool as base

mode = os.environ['WEAVE_MODE']
ops = base.old.ops


def repeated(a):
    return f'{a[0]:03d}/{a[0]:04d}'


def rgb(a):
    return f'[{a[0]};{a[1]};{a[2]}]'


class Index(base.Pool):
    def test_exclusions(self):
        for fn in [lambda x: f'{x!r}!', lambda x: f'{x:065d}!',
                   lambda x: f'{x:.2f}!', lambda x: f'{x + 1}!',
                   lambda x: f'{x}', lambda x: f'{x[0]!r}!',
                   lambda x: f'{x[0]:.1f}']:
            self.assertNotIn('BUILD_WEAVE', ops(fn))

    def test_shape(self):
        self.assertIn('BUILD_WEAVE', ops(rgb))
        if mode == 'indexed':
            self.assertEqual(ops(rgb).count('WEAVE_FIELD'), 3)
            self.assertEqual(ops(rgb).count('BINARY_OP'), 3)
        else:
            self.assertEqual(ops(rgb).count('WEAVE_SUBSCR'), 3)
            self.assertNotIn('BINARY_OP', ops(rgb))
        if mode == 'reuse':
            self.assertIn('WEAVE_SAVE', ops(repeated))
            self.assertIn('WEAVE_REUSE', ops(repeated))
        else:
            self.assertNotIn('WEAVE_REUSE', ops(repeated))

    def test_hook(self):
        events = []
        class Value:
            def __format__(self, spec):
                events.append(spec)
                return str(len(events))
        class Container(tuple):
            def __getitem__(self, key):
                events.append(key)
                return Value()
        self.assertEqual(repeated(Container((123,))), '2/4')
        self.assertEqual(events, [0, '03d', 0, '04d'])

    def test_mutation(self):
        class Mutator:
            def __format__(self, spec):
                x[0] = 99
                return 'first'
        for x in ([Mutator()], {0: Mutator()}):
            self.assertEqual(repeated(x), 'first/0099')

    def test_subclass_and_stateful_element(self):
        events = []
        class Number(int):
            def __format__(self, spec):
                events.append(spec)
                return str(len(events))
        self.assertEqual(repeated((Number(4),)), '1/2')
        self.assertEqual(events, ['03d', '04d'])

    def test_rebind(self):
        if mode != 'reuse':
            self.skipTest('requires saved tuple')
        def tracer(frame, event, arg):
            if frame.f_code is repeated.__code__:
                frame.f_trace_opcodes = True
                if event == 'opcode' and frame.f_lasti == second:
                    frame.f_locals['a'] = (8,)
            return tracer
        second = [i.offset for i in dis.get_instructions(repeated)
                  if i.opname.startswith('LOAD_FAST')][-1]
        old = sys.gettrace()
        try:
            sys.settrace(tracer)
            self.assertEqual(repeated((7,)), '007/0008')
        finally:
            sys.settrace(old)

    def test_custom_scope(self):
        class Scope(dict):
            def __getitem__(self, name):
                return (next(values),)
        values = iter([11, 12])
        co = compile("f'{a[0]}|{a[0]}'", '<lookup>', 'eval')
        self.assertNotIn('WEAVE_SAVE', ops(co))
        self.assertEqual(eval(co, {}, Scope()), '11|12')

    def test_first_raises(self):
        events = []
        class Bad:
            def __getitem__(self, key):
                events.append(key)
                raise KeyError('stop')
        with self.assertRaisesRegex(KeyError, 'stop'):
            repeated(Bad())
        self.assertEqual(events, [0])
        class Stop:
            def __format__(self, spec):
                raise RuntimeError('format first')
        a = (Stop(),)
        with self.assertRaisesRegex(RuntimeError, 'format first'):
            f'{a[0]}{a[2]}'

    def test_complex_and_dynamic(self):
        order = []
        def key(k):
            order.append(k)
            return k
        x = [1, 2, 3]
        self.assertEqual(f'{x[key(2)]}:{x[key(0)]}', '3:1')
        self.assertEqual(order, [2, 0])
        self.assertEqual(f'{x[-1]}:{x[1:]}', '3:[2, 3]')
        self.assertEqual(f'{x[0]:{x[2]}d}', '  1')
        class Key:
            def __index__(self):
                order.append(7)
                return 1
        k = Key()
        self.assertEqual(f'{x[k]}:{x[k]}', '2:2')
        self.assertEqual(order, [2, 0, 7, 7])

    def test_reference_balance(self):
        x = (int('1000001'),)
        before = sys.getrefcount(x), sys.getrefcount(x[0])
        for i in range(1000):
            self.assertEqual(repeated(x), '1000001/1000001')
            with self.assertRaises(IndexError):
                f'{x[0]}{x[0]}{x[4]}'
        self.assertEqual((sys.getrefcount(x), sys.getrefcount(x[0])), before)
        class Obj:
            def __format__(self, spec):
                return 'ok'
        class SecondFails:
            def __getitem__(self, key):
                if hasattr(self, 'ref'):
                    raise ValueError
                value = Obj()
                self.ref = weakref.ref(value)
                return value
        a = SecondFails()
        with self.assertRaises(ValueError):
            repeated(a)
        gc.collect()
        self.assertIsNone(a.ref())

    def test_values(self):
        for x in (-2**90, -123, 0, 4, 2**31, True, False, 8**200):
            expect = format(x, '03d') + '/' + format(x, '04d')
            for a in ((x,), [x], {0: x}):
                self.assertEqual(repeated(a), expect)
        for a in ((), [], {}, None, 'abc', (1.3,), ('🐈',)):
            with self.assertRaises(Exception) as want:
                format(a[0], '03d')
            with self.assertRaises(type(want.exception)) as got:
                repeated(a)
            self.assertEqual(got.exception.args, want.exception.args)

    def test_extended(self):
        source = "def show(x):\n    if False: y = 'orphan'\n"
        source += ''.join("    y = 'k%d'\n" % i for i in range(300))
        source += "    return f'" + '{x[0]:03d}' * 16 + "'"
        ns = {}
        exec(marshal.loads(marshal.dumps(compile(source, '<extended>', 'exec'))), ns)
        self.assertEqual(ns['show']((2,)), '002' * 16)
        if mode == 'reuse':
            self.assertEqual(ops(ns['show']).count('WEAVE_REUSE'), 8)


if __name__ == '__main__':
    os.environ['WEAVE_EXTRA_REF'] = '1'
    unittest.main(verbosity=2)
