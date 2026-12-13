import dis
import random
import sys
import unittest


def parse(s, a, b):
    return int(s[a:b])


def show(s, a, b):
    return f'[{int(s[a:b]):06d}]'


def reference(s, a, b):
    part = s[a:b]
    return int(part)


def outcome(fn, *args):
    try:
        return fn(*args)
    except Exception as exc:
        return type(exc), exc.args


class Decimal(unittest.TestCase):
    def test_codegen(self):
        for fn in (parse, show):
            self.assertIn('WEAVE_PARSE', [i.opname for i in dis.get_instructions(fn)])
        for fn in (reference, lambda s: int(s[::2]), lambda s: int(s[1:], base=0)):
            self.assertNotIn('WEAVE_PARSE', [i.opname for i in dis.get_instructions(fn)])

    def test_values(self):
        rng = random.Random(431)
        values = ['00001234', '2147483648', '-001', '+12', '２１', '١٢', '1_2',
                  '12\0', ' 07 ', '0x10', '', '3e6', b'001', bytearray(b'52'),
                  '9'*5000, '10000000']
        values.extend(str(rng.randrange(10**8)) for _ in range(500))
        for s in values:
            for a, b in [(None, None), (-5, -1), (True, 4), (2, 0),
                         (0, 10**40), (0, 8), (1, 4), (0.0, 3)]:
                expected = outcome(reference, s, a, b)
                self.assertEqual(outcome(parse, s, a, b), expected)
                if type(expected) is int:
                    expected = '[' + format(expected, '06d') + ']'
                self.assertEqual(outcome(show, s, a, b), expected)

    def test_shadow(self):
        calls = []

        def int(*args):
            calls.append(args)
            return 42

        s = '01234'
        self.assertEqual(int(s[1:3]), 42)
        self.assertEqual(f'[{int(s[1:3]):06d}]', '[000042]')
        self.assertEqual(calls, [('12',), ('12',)])

    def test_order(self):
        events = []

        class Value:
            def __int__(self):
                events.append('int')
                return 789

        class Source(str):
            def __getitem__(self, key):
                events.append(key)
                return Value()

        def bound():
            events.append('bound')
            return 3

        s = Source('123')
        self.assertEqual(int(s[:bound()]), 789)
        self.assertEqual(events, ['bound', slice(None, 3), 'int'])

    def test_monitor(self):
        old = sys.gettrace()
        try:
            sys.settrace(lambda *a: None)
            self.assertEqual(parse('012', 0, 3), 12)
            self.assertEqual(show('012', 0, 3), '[000012]')
        finally:
            sys.settrace(old)


if __name__ == '__main__':
    unittest.main()
