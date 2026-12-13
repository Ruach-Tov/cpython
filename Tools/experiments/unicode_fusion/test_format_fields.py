"""Weave formatting foundations. Run with the private _common extension."""
import html
import json
import math
import random
import struct
import sys
import unittest

from _common import cave_prompt
from common import (
    FORMAT_DECIMAL, FORMAT_FLOAT, FORMAT_STRING, TEXT,
    compose, eager, escaped_html, field, quoted, render, template, text, value,
)


class Formatting(unittest.TestCase):
    def check(self, plan, expected):
        self.assertEqual(eager(plan), expected)
        # Bypass render's eager escape hatch to require native execution.
        self.assertEqual(compose(plan, False), expected)
        self.assertEqual(compose(plan, True), expected.encode())

    def test_cave_prompt(self):
        for turn, room in [(0, 0), (698, 17), (1000, -7)]:
            plan = (text('[turn ') + field(turn, '03d') + text(' | room ')
                    + field(room, '03d') + text('] >>> '))
            self.assertEqual(plan, template('[turn {:03d} | room {:03d}] >>> ', turn, room))
            self.assertEqual(cave_prompt(False, turn, room), render(plan))
            self.assertEqual(cave_prompt(True, turn, room), render(plan, True))
            self.check(plan, f'[turn {turn:03d} | room {room:03d}] >>> ')

        self.assertIsNone(cave_prompt(True, 2**80, 0))
        self.assertIsNone(cave_prompt(False, 0, True))

    def test_shared_program(self):
        who, score, clock = '🐈<É>', -7, 2.675
        plan = (text('Player ') + field(who, '>8s') + text(' has ')
                + field(score, '04d') + text(' points in ') + field(clock, '.2f'))
        self.assertEqual(plan, template('Player {name:>8s} has {0:04d} points in {1:.2f}',
                                        score, clock, name=who))
        self.assertEqual([op for op, _ in plan[1::2]],
                         [FORMAT_STRING, FORMAT_DECIMAL, FORMAT_FLOAT])
        expected = f'Player {who:>8s} has {score:04d} points in {clock:.2f}'
        self.check(plan, expected)
        self.check(escaped_html(quoted(plan)) + value([1, True]),
                   html.escape(json.dumps(expected, ensure_ascii=False)) + '[1, true]')

    def test_widths(self):
        for n in [0, -1, 42, 10**18, -2**63, 2**64-1, 1-2**64]:
            for spec in ['', 'd', '0', '01', '04d', '064d']:
                self.assertEqual(field(n, spec)[0][0], FORMAT_DECIMAL)
                for prefix in ['', 'é', '猫', '🐈']:
                    self.check(text(prefix) + field(n, spec), prefix + format(n, spec))
        for s in ['', 'a\0b', 'e\u0301', '🐈', 'a'*80]:
            for spec in ['', 's', '3', '<4s', '>64', '64s']:
                self.assertEqual(field(s, spec)[0][0], FORMAT_STRING)
                self.check(field(s, spec), format(s, spec))

    def test_binary64(self):
        rng = random.Random(4816)
        samples = [0., -0., 1.5, 2.5, -0.0001, 5e-324, sys.float_info.max,
                   math.inf, -math.inf, math.nan]
        samples.extend(struct.unpack('>d', rng.randbytes(8))[0] for _ in range(10000))
        for x in samples:
            if math.isfinite(x):
                self.assertEqual(field(x)[0][0], FORMAT_FLOAT)
            self.assertEqual(field(x, '.2f')[0][0], FORMAT_FLOAT)
            self.check(template('{} {:.0f} {:.2f} {:.17f} {:f}', x, x, x, x, x),
                       f'{x} {x:.0f} {x:.2f} {x:.17f} {x:f}')

    def test_unsupported_and_conversions(self):
        for x, spec in [(True, ''), (2**64, '04d'), (2**120, 'x'), (27, '065d'),
                        ('猫', '^8'), ('a', '04'), (1.25, '+.2f'), (math.inf, '')]:
            self.assertEqual(field(x, spec)[0][0], TEXT)
            self.check(field(x, spec), format(x, spec))
        for fmt, args in [('{{{!r}}} {!a} {!s}', ('猫', '🐈', 7)),
                          ('{0:{1}d}', (7, '04')), ('{0[0]}', (['hi'],)),
                          ('{0.real}', (3+4j,)), ('{0} {0:04d}', (2,))]:
            self.check(template(fmt, *args), fmt.format(*args))

    def test_errors(self):
        for fmt, args in [('{', ()), ('{0} {}', (3, 4)), ('{missing}', ()),
                          ('{:d}', ('bad',)), ('{:bogus}', (7,)), ('{!z}', (1,)),
                          ('{1}', (1,)), ('{:..2f}', (3.5,))]:
            with self.assertRaises(Exception) as ref:
                fmt.format(*args)
            with self.assertRaises(type(ref.exception)) as got:
                template(fmt, *args)
            self.assertEqual(got.exception.args, ref.exception.args)

    def test_order_and_replay(self):
        log = []

        class Number(int):
            def __format__(self, spec):
                log.append(spec)
                if spec == 'stop':
                    raise RuntimeError(spec)
                return 'custom'

        n = Number(7)
        plan = template('{:04d}|{:s}', n, n)
        self.check(plan, 'custom|custom')
        # An unsupported JSON operand forces the entire program to retry.
        self.assertEqual(render(plan + value(2**100)), 'custom|custom' + str(2**100))
        self.assertEqual(log, ['04d', 's'])
        log.clear()
        with self.assertRaises(RuntimeError):
            template('{:first}{:stop}{:last}', n, n, n)
        self.assertEqual(log, ['first', 'stop'])
        log.clear()
        with self.assertRaises(KeyError):
            template('{:once}{missing}', n)
        self.assertEqual(log, ['once'])

    def test_surrogate(self):
        plan = field('a\ud800', '>4') + field(-3, '04d')
        self.assertEqual(render(plan), '  a\ud800-003')
        with self.assertRaises(UnicodeEncodeError):
            render(plan, True)

    def test_native_rejection_and_cleanup(self):
        x = float('1.25')
        plan = (field(x, '.2f') + field('a', '64')) * 32
        refs = sys.getrefcount(x)
        for bad in [(FORMAT_DECIMAL, (True, 3)), (FORMAT_DECIMAL, (1, 65)),
                    (FORMAT_STRING, ('x', 2**128)), (FORMAT_FLOAT, (1., 18)),
                    (FORMAT_FLOAT, (math.inf, -1)), (FORMAT_FLOAT, ())]:
            self.assertIsNone(compose(plan + (bad,), False))
        self.check(plan, ('1.25' + 'a'.ljust(64)) * 32)
        self.assertEqual(sys.getrefcount(x), refs)


if __name__ == '__main__':
    unittest.main(verbosity=2)
