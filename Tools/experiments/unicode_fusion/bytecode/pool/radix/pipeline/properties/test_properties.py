import math
import random
import struct
import sys
import unittest

from adapter import excludes, variant

control = variant(False)
proof = variant()
reject = '\x1b\r\n'


class TestProof(unittest.TestCase):
    def test_join(self):
        self.assertTrue(excludes(reject, '\t', ['α', '😃'], [[1, -2.5], (None, False)]))
        self.assertTrue(excludes('\n', '\n', [], [[], ['one'], []]))
        self.assertFalse(excludes('\n', '\n', ['title'], [['row']]))
        self.assertFalse(excludes('\x00', '', ['a\0b'], []))
        self.assertFalse(excludes('α', '', [], [['α']]))
        self.assertFalse(excludes('e', '', [], [[1.0]]))  # possible exponent
        self.assertTrue(excludes('e', '', [], [[10]]))
        self.assertTrue(excludes('"\\,', ',', [], [[math.nan]]))
        self.assertFalse(excludes('"\\,', ',', [], [[1,2]]))

    def test_alphabets(self):
        rng = random.Random(333)
        values = [0, -1, -(2**63), 2**63-1, math.inf, -math.inf, math.nan,
                  -0.0, 5e-324, sys.float_info.max, None, True, False, '🙂\r']
        values += [struct.unpack('d', rng.randbytes(8))[0] for _ in range(10000)]
        for v in values:
            for c in set(str(v)):
                self.assertFalse(excludes(c, '', [v], []), (c, v))
        self.assertTrue(excludes(reject, ' ', values[:-10001], [values[-10000:]]))

    def test_unknown(self):
        class S(str): pass
        class F(float): pass
        class I(int): pass
        class L(list):
            def __iter__(self): raise AssertionError
        for v in (S('a'), F(1), I(1), 10**5000, b'bytes', object()):
            self.assertFalse(excludes(reject, '', [v], []))
        self.assertFalse(excludes(reject, '', [], [L()]))
        self.assertFalse(excludes(reject, '', [], iter(())))

    def test_fallback_order(self):
        log = []
        class Special(float):
            def __str__(self):
                log.append(float(self))
                if self == 3:
                    raise ValueError('stop')
                return 'one'
        for m in (control, proof):
            log.clear()
            with self.assertRaisesRegex(ValueError, 'stop'):
                m.tabulate([[Special(1), 4.5, Special(3), Special(4)]])
            self.assertEqual(log, [1, 3])

    def test_crossing(self):
        parts = ['\x1b]8;;uri', 'more\x1b\\label\x1b]8;;\x1b\\']
        self.assertFalse(any(control._ansi_codes.search(p) for p in parts))
        self.assertTrue(control._ansi_codes.search('\t'.join(parts)))
        self.assertFalse(excludes(reject, '\t', [], [parts]))

    def test_tables(self):
        rng = random.Random(3)
        pool = [1.2, -3, 0, '🤖', '界', 'a\nb', 'x\r', '\x1b[31mred\x1b[0m',
                b'bytes', None, False, 'foo', '\x1b', -math.inf, math.nan]
        for i in range(300):
            rows = [[rng.choice(pool) for _ in range(4)] for j in range(i%7)]
            options = dict(headers=['a','b','c','d'], tablefmt=rng.choice(
                ['plain', 'simple', 'grid', 'html', 'github']), floatfmt=',.2f')
            self.assertEqual(control.tabulate(rows, **options), proof.tabulate(rows, **options))

    def test_large_int(self):
        if sys.get_int_max_str_digits():
            for m in (control, proof):
                with self.assertRaises(ValueError):
                    m.tabulate([[10**sys.get_int_max_str_digits()]])


if __name__ == '__main__':
    unittest.main()
