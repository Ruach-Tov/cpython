import dis
import importlib.util
import gc
import marshal
import random
import sys
import unittest


def score(s):
    return int(s[:4])*3 + int(s[4:])


def clock(s):
    return int(s[:2])*3600 + int(s[3:5])*60 + int(s[6:8])


def product(s):
    return (int(s[:8], 16) * int(s[8:16], 16) + int(s[16:])) * 99999999999999


def ref(s):
    x = int(s[:4])
    y = x * 3
    return y + int(s[4:])


def outcome(fn, arg):
    try:
        return fn(arg)
    except Exception as e:
        return type(e), e.args


class Native(unittest.TestCase):
    def test_codegen(self):
        magic = int.from_bytes(importlib.util.MAGIC_NUMBER[:2], "little")
        expected = {53714: [1, 1, 0, 2], 53715: [8, 8, 4, 5]}[magic]
        self.assertEqual([op.arg for op in dis.get_instructions(clock)
                          if op.opname == "WEAVE_ARITH"][:4], expected)
        for fn in (lambda s: int(s[:2]) - 3, lambda s: int(s[:len(s)]) * 3,
                   lambda s: int(s[:2]) + s, lambda s: s * 3):
            self.assertNotIn('WEAVE_ARITH', [op.opname for op in dis.get_instructions(fn)])
        self.assertEqual(marshal.loads(marshal.dumps(clock.__code__)), clock.__code__)

    def test_range(self):
        for h in range(24):
            for m in range(60):
                self.assertEqual(clock('%02d:%02d:42' % (h, m)), h*3600 + m*60 + 42)
        for a in [0, 1, 1024, 2**30-1, 2**31-1, 2**31, 2**32-1]:
            for b in [0, 2, 2**31-1, 2**32-1]:
                result = product('%08x%08x7' % (a, b))
                self.assertIs(type(result), int)
                self.assertEqual(result, (a*b+7)*99999999999999)

    def test_differential(self):
        rng = random.Random(192)
        for s in ['', '9999', '1234-1', '１２３４６', '1_2333', '+0053', '1234x',
                  b'101088', ' 101' + '1'*6000, '1010' + '9'*180, '0012\x00']:
            self.assertEqual(outcome(score, s), outcome(ref, s))
        for _ in range(10000):
            s = '%04d%d' % (rng.randrange(10000), rng.randrange(-2**40, 2**40))
            self.assertEqual(score(s), ref(s))

    def test_signs(self):
        def combine(s):
            return int(s[:8], 16) * int(s[8:16], 16) + int(s[16:])

        def baseline(s):
            a, b, c = s[:8], s[8:16], s[16:]
            return int(a, 16) * int(b, 16) + int(c)

        for a in ['-FFFFFFF', '+ABCDEF1', '-0000000', '7FFFFFFF', 'FFFFFFFF']:
            for b in ['-AAAAAAA', '-0000001', '+0000001', '80000000']:
                for c in ['-', '+', '-0', '+7', '-10', '1_2', '９', '9'*100]:
                    s = a + b + c
                    self.assertEqual(outcome(combine, s), outcome(baseline, s))

    def test_effects(self):
        log = []

        class X(int):
            def __mul__(self, v):
                log.append(('mul', v))
                return self

            def __add__(self, v):
                log.append('add')
                return 'custom'

        def run(s, int):
            return int(s[:2])*3 + int(s[2:])

        def convert(s):
            log.append(s)
            return X(s)

        self.assertEqual(run('1213', convert), 'custom')
        self.assertEqual(log, ['12', ('mul', 3), '13', 'add'])
        log.clear()

        class Bad(str):
            def __getitem__(self, key):
                log.append(key)
                if key.start:
                    raise LookupError
                return '1234'

        with self.assertRaises(LookupError):
            score(Bad('1234'))
        self.assertEqual(log, [slice(None, 4), slice(4, None)])

    def test_mixed(self):
        class Right:
            def __radd__(self, value):
                gc.collect()
                return type(value), value

        def run(s, int):
            return int(s[:4])*3 + int(s[4:])

        def convert(x):
            return 4012 if x == '4012' else Right()
        self.assertEqual(run('4012?', convert), (int, 12036))
        for _ in range(500):
            with self.assertRaises(ValueError):
                score('4012bad')

    def test_trace(self):
        old = sys.gettrace()
        try:
            sys.settrace(lambda *args: None)
            self.assertEqual(score('12345678'), 1234*3+5678)
        finally:
            sys.settrace(old)


if __name__ == '__main__':
    unittest.main()
