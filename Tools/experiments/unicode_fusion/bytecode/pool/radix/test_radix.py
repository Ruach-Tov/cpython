"""Exercise the private opcode, fallback call and cache key boundaries."""
import dis
import marshal
import os
from pathlib import Path
import random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'subscript'))
import test_index


def parse(s, a, b):
    return int(s[a:b], 16)


def show(s):
    return f'{int(s[1:3], 16):03d}|{int(s[-3:-1], 16):04X}'


def outcome(fn, *args):
    try:
        return fn(*args)
    except Exception as err:
        return type(err), err.args


class Radix(test_index.Index):
    def test_shape_radix(self):
        for co in (show.__code__, marshal.loads(marshal.dumps(show.__code__))):
            names = [i.opname for i in dis.get_instructions(co)]
            self.assertEqual(names.count('WEAVE_PARSE'), 2)
            # Tail duplication may copy the final field and build into both exits.
            self.assertGreaterEqual(names.count('WEAVE_FIELD'), 2)
            self.assertIn('BUILD_WEAVE', names)
        self.assertEqual(show('!0F5a!'), '015|005A')

    def test_base_and_overflow(self):
        rng = random.Random(719)
        inputs = ['aA','39','0xA',' 7 ', '-8', '+6', '０５', '١٢', 'a_b', '12_3',
                  '00', '00001234', '7fffffff', '80000000', 'Ffffffff', '111111111',
                  '1_','10', '', '🐈', '1\0', '9'*512, b'34', ['7'], 'ZzZzZzZz']
        inputs += [''.join(rng.choices('0123456789abcdef', k=rng.randrange(1, 10))) for _ in range(50)]
        for base in range(2, 37):
            fn = eval('lambda s, a, b: int(s[a:b], %d)' % base)
            self.assertIn('WEAVE_PARSE', test_index.ops(fn))
            for s in inputs:
                for a, b in [(None, None), (-6, -1), (-128, 512), (2, 4), (0, 0),
                             (0, 10**80), (True, 4), (4, -30)]:
                    self.assertEqual(outcome(fn, s, a, b), outcome(int, s[a:b], base))
        for fn in [lambda s: int(s[:], 0), lambda s: int(s[::2], 16),
                   lambda s: int(s[:], base=2), lambda s: int(s[:], 37)]:
            self.assertNotIn('WEAVE_PARSE', test_index.ops(fn))

    def test_formats(self):
        rng = random.Random(19)
        values = [0, 1, -1, True, False, 2**30-1, -(2**30-1), 2**100, None, 'x']
        values += [rng.randint(-2**30, 2**30) for i in range(500)]
        for letter in 'dboxX':
            for prefix in ['', '0', '01', '03', '010', '064']:
                spec = prefix + letter
                fn = eval("lambda v: f'🐈{v:" + spec + "}'")
                for x in values:
                    got = outcome(fn, x)
                    want = outcome(format, x, spec)
                    self.assertEqual(got, '🐈' + want if isinstance(want, str) else want)

    def test_shadow(self):
        events = []
        def int(s, base):
            events.append(('call', s, base))
            return 15
        class Custom(str):
            def __getitem__(self, item):
                events.append(('get', item))
                return 'AB'
        def bound():
            events.append('bound')
            return 2
        s = Custom('123')
        self.assertEqual(f'{int(s[:bound()], 16):03X}!', '00F!')
        self.assertEqual(events, ['bound', ('get', slice(None, 2)), ('call', 'AB', 16)])
        s = '123'
        self.assertEqual(int(s[:2], 16), 15)
        self.assertEqual(events[-1], ('call', '12', 16))

    def test_effects(self):
        events = []
        class Source(str):
            def __getitem__(self, key):
                events.append(key)
                return str(len(events))
        s = Source('ab')
        for _ in range(40):
            a = parse(s, 0, 2)
            self.assertEqual(a, int(str(len(events)), 16))
        class Bound:
            def __index__(self):
                events.append('index')
                return 2
        self.assertEqual(parse('12', None, Bound()), 18)
        self.assertEqual(events[-1], 'index')
        class Bad:
            def __getitem__(self, item):
                raise LookupError(17)
        with self.assertRaisesRegex(LookupError, '17'):
            parse(Bad(), 0, 2)

    def test_cache_keys(self):
        for i in range(1000):
            v = (i * 7351) % 1081
            s = '%08x' % v
            self.assertEqual(parse(s, 0, 8), v)
            self.assertEqual(f'{v:X}|{v:03d}', '%X|%03d' % (v, v))
            self.assertEqual(f'{v:x}|{v:03d}', '%x|%03d' % (v, v))
            self.assertEqual(f'{s}{v}!', s + str(v) + '!')
            self.assertEqual(f'!{v}{s}', '!' + str(v) + s)
        self.assertEqual(f'{s:}!', s+'!')
        for n in range(90):
            s = 'a' * n
            self.assertEqual(f'{s}\0{v:06o}', s + '\0' + format(v, '06o'))
        x = 89
        self.assertIsNot(f'{x:03d}!', f'{x:03d}!')

    def test_suspended_and_unwind(self):
        import gc
        def gen(s, a):
            return f'{int(s[:], 16):08x}/{a[(yield 1)]}'
        for s, expected in [('7fffffff', '7fffffff'), ('80000000', '80000000'),
                            ('00', '00000000'), ('ff', '000000ff')]:
            it = gen(s, [25])
            self.assertEqual(next(it), 1)
            gc.get_referents(it)
            gc.collect()
            with self.assertRaises(StopIteration) as stop:
                it.send(0)
            self.assertEqual(stop.exception.value, expected + '/25')
            it = gen(s, [])
            next(it)
            with self.assertRaises(IndexError):
                it.send(0)

    def test_monitoring(self):
        def fn(s):
            return int(s[1:3], 16)
        mon = sys.monitoring
        calls = []
        def event(code, offset, func, arg):
            if code is fn.__code__:
                calls.append(func)
        mon.use_tool_id(2, 'weave-radix')
        try:
            mon.register_callback(2, mon.events.CALL, event)
            mon.set_local_events(2, fn.__code__, mon.events.CALL)
            self.assertEqual(fn('ABCD'), 188)
            self.assertEqual(calls, [int])
        finally:
            mon.set_local_events(2, fn.__code__, 0)
            mon.register_callback(2, mon.events.CALL, None)
            mon.free_tool_id(2)

    def test_reentrant(self):
        super().test_reentrant()
        calls = []
        class Change:
            def __format__(self, spec):
                calls.append(show('!0F5a!'))
                return str(len(calls))
        x = Change()
        s = '7fffffff'
        for i in range(100):
            self.assertEqual(f'{int(s[:],16):X}:{x}', '7FFFFFFF:' + str(i+1))
        self.assertEqual(calls, ['015|005A'] * 100)

    def test_refcounts_and_errors(self):
        s = 'a' * 120
        before = sys.getrefcount(s)
        for i in range(1000):
            self.assertEqual(parse(s, 2, 4), 170)
            with self.assertRaises(ValueError):
                parse(s, 2, 2)
        self.assertEqual(sys.getrefcount(s), before)


if __name__ == '__main__':
    os.environ['WEAVE_EXTRA_REF'] = '1'
    unittest.main(verbosity=2)
