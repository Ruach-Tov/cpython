import dis
import gc
import marshal
import random
import sys
import unittest


def example(s):
    return f"{int(s[2:4], 16) * 2 + 1:04d}"


def field(s):
    return f"{int(s[:8], 16)*2+1:08d}"


def flags(fn):
    return [i.arg for i in dis.get_instructions(fn) if i.opname == 'WEAVE_ARITH']


class Pipeline(unittest.TestCase):
    def test_operations(self):
        # The flow graph can duplicate an operation on the fallback path.
        self.assertEqual(flags(example), [8, 4])
        self.assertEqual(set(flags(lambda s: int(s[:2])*3)), {9})
        self.assertEqual(set(flags(lambda s: int(s[:2])+3)), {5})
        self.assertEqual(set(flags(lambda s: f"{int(s[:2])+3:,d}")), {5})
        self.assertEqual(set(flags(lambda s: f"{int(s[:2])*3!r}")), {9})
        self.assertEqual(marshal.loads(marshal.dumps(field.__code__)), field.__code__)
        for n in range(256):
            self.assertEqual(example('AA%02x' % n), '%04d' % (2*n+1))

    def test_differential(self):
        rng = random.Random(101)
        for spec in ('04d', '064b', '012X', '08x', '09o', 'd'):
            fn = eval('lambda s: f"🐈{int(s[:8],16)*2+1:' + spec + '}!"')
            self.assertEqual(flags(fn), [8, 4])
            for x in [0, -1, 2**30-1, 2**30, 2**31, 2**32-1] + [
                    rng.randrange(-2**27, 2**30) for _ in range(2000)]:
                self.assertEqual(fn('%x' % x), '🐈' + format(2*x+1, spec) + '!')

    def test_bailout(self):
        for s in ['+F', '-F', ' 12 ', '2_3', '１２', b'10', 'FFFFFFFF']:
            self.assertEqual(field(s), format(2*int(s, 16)+1, '08d'))
        for s in ['-', 'XX', '', '1_']:
            with self.assertRaises(ValueError):
                field(s)

    def test_custom(self):
        log = []

        class Value:
            def __mul__(self, other):
                log.append(('mul', other))
                return self

            def __format__(self, spec):
                log.append(('format', spec))
                gc.collect()
                return '🐈'

        def render(s, int):
            return f"{int(s[:2])*2:04d}:{int(s[2:])*3:03X}"

        def convert(x):
            log.append(x)
            return Value()

        self.assertEqual(render('1234', convert), '🐈:🐈')
        self.assertEqual(log, ['12', ('mul', 2), ('format', '04d'),
                               '34', ('mul', 3), ('format', '03X')])

    def test_error_after_native(self):
        def render(s):
            return f"{int(s[:4])*2:08d}/{int(s[4:])+1:04d}"

        for _ in range(500):
            with self.assertRaises(ValueError):
                render('1234bad')
        self.assertEqual(render('12340009'), '00002468/0010')

    def test_trace(self):
        old = sys.gettrace()
        try:
            sys.settrace(lambda *args: None)
            self.assertEqual(field('ABCDE'), '01407421')
        finally:
            sys.settrace(old)


if __name__ == '__main__':
    unittest.main()
