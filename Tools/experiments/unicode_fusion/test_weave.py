"""Differential tests for reusable Weave programs."""
import gc
import random
import struct
import sys
import unittest
import weakref

import weave
from _common import _bind_plan


class Reusable(unittest.TestCase):
    def compare(self, plan, fmt, *args, **kw):
        for fn, utf8 in [(plan.render, False), (plan.render_utf8, True)]:
            try:
                expected = fmt.format(*args, **kw)
                if utf8:
                    expected = expected.encode()
            except Exception as exc:
                with self.assertRaises(type(exc)) as got:
                    fn(*args, **kw)
                self.assertEqual(got.exception.args, exc.args)
            else:
                self.assertEqual(fn(*args, **kw), expected)

    def test_polymorphic(self):
        fmt = '[{}] {}'
        plan = weave.compile(fmt)
        for v in [1, 2, 0.25, 1e300, '🐈', '猫', '', -2**63, 2**120,
                  None, True, -0., float('nan'), float('inf'), '\ud800', 42] * 10:
            self.compare(plan, fmt, v, v)

    def test_shapes(self):
        for fmt in ['', '{{}}', '🕯️', '{:03d}', '{1:04d} {0} {1}', '{x} {y:>5s}',
                    '{0:03d} {x} {0:03d}', '{:d} {} {y}', '{:>5}', '{:.2f}',
                    '{}'*20, '{x:.2f}'*18, '{:064d}', '{0}{0}{0}', '{猫}']:
            plan = weave.compile(fmt)
            self.compare(plan, fmt, *range(30), y='😺', x=2.25, 猫='Kitten')
            self.compare(plan, fmt, -27, -10, x='a', y='éb')
            self.compare(plan, fmt)

    def test_fallback(self):
        for fmt in ['{', '{} {0}', '{:bogus}', '{:0{w}d}', '{0!r}', '{0[1]}',
                    '{0.real}', '{x!a}', '{:x}', '{x} {missing}', '{:03d}']:
            p = weave.compile(fmt)
            for v in [1, 1.2, '🐈', (3, 4), False]:
                self.compare(p, fmt, v, w=5, x=v)

    def test_reentrant(self):
        p = weave.compile('{:03d}/{}')
        calls = []

        class Hook(int):
            def __format__(self, spec):
                calls.append(spec)
                return p.render(42, 'ok')

        self.assertEqual(p.render_utf8(1, Hook()), b'001/042/ok')
        self.assertEqual(p.render(Hook(), Hook()), '042/ok/042/ok')
        self.assertEqual(calls, ['', '03d', ''])
        self.assertEqual(p.render(7, 8), '007/8')

    def test_exceptions(self):
        calls = []

        class Hook:
            def __format__(self, spec):
                calls.append(spec)
                if spec == '03d':
                    raise RuntimeError('stop')
                return 'ok'

        plan = weave.compile('{} {:03d} {}')
        with self.assertRaisesRegex(RuntimeError, 'stop'):
            plan.render(Hook(), Hook(), Hook())
        self.assertEqual(calls, ['', '03d'])
        self.assertEqual(plan.render(1, 2, 3), '1 002 3')

    def test_generated(self):
        rng = random.Random(57)
        fmt = '{1:04d} {0:>6} {2} {2:.2f} {1:064d}'
        plan = weave.compile(fmt)
        for _ in range(10000):
            x = struct.unpack('>d', rng.randbytes(8))[0]
            self.compare(plan, fmt, rng.choice(['', '🐈', 'café', '猫', 'a\0b']),
                         rng.randrange(1-2**64, 2**64), x)

    def test_no_retention(self):
        class Custom:
            pass

        p = weave.compile('{}')
        v = Custom()
        ref = weakref.ref(v)
        p.render(v)
        del v
        gc.collect()
        self.assertIsNone(ref())
        s = '猫' * 10003
        count = sys.getrefcount(s)
        for _ in range(100):
            p.render_utf8(s)
        self.assertEqual(sys.getrefcount(s), count)

    def test_invalid_tape(self):
        for row in [(), (0, 5, 0), (7, -1, 5), (7, 0, 99), (2**100, 0, 0),
                    (7, 2**100, 1), (7, [], 4), (7, 0, 2**80)]:
            with self.assertRaises((ValueError, OverflowError)):
                _bind_plan('', ((0, 'literal', 0), row))
        with self.assertRaises(TypeError):
            weave.compile(17)


if __name__ == '__main__':
    unittest.main(verbosity=2)
