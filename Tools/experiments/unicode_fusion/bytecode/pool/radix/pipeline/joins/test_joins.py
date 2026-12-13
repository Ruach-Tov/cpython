import random
import sys
import unittest
from pathlib import Path

import asciichartpy
from recognize import attempt, compile_module

expr = r"""def render(rows):
    return '\n'.join([''.join(x).rstrip() for x in rows])
"""


def reference(rows, inner, outer):
    return outer.join([inner.join(row).rstrip() for row in rows])


class Checks(unittest.TestCase):
    def check(self, rows, inner='', outer='\n'):
        result = attempt(rows, inner, outer)
        expected = reference(rows, inner, outer)
        self.assertEqual(result, expected)
        self.assertEqual(hash(result), hash(expected))
        self.assertEqual(result.isascii(), expected.isascii())

    def test_random(self):
        rng = random.Random(42)
        pool = ['', ' ', 'xy', '\t', '\x1c', '\0', '\r\n', 'a\u3000',
                '界', '🐈', '\ud800', 'é', '\xa0', 'e\u0301', '     ', 'X\t']
        for _ in range(12000):
            rows = [rng.choices(pool,k=rng.randrange(10)) for i in range(rng.randrange(8))]
            self.check(rows, rng.choice(['', '', '', rng.choice(pool)]), rng.choice(pool))

    def test_edges(self):
        self.check([[], ['']]*80, '🐈', '')
        self.check((('abc\u3000', ' ', ''),), '', '🐈')
        self.check([['a','', ' ']], 'x\t', '')
        self.check([['x']*5000+[' ']*5000, ['🐈']*1000, ['界']*500])
        for i in range(sys.maxunicode+1):
            if chr(i).isspace():
                self.check([['foo'+chr(i), chr(i), ''], [chr(i)]*3])

    def test_cost_guard(self):
        rows = [['x', 'y']*40 for _ in range(24)]
        self.assertIsNone(attempt(rows, '', '\n'))
        m, _ = compile_module(expr, 'test')
        self.assertEqual(m.render(rows), reference(rows, '', '\n'))
        self.check([[' ']*80 for _ in range(24)])
        rng = random.Random(6)
        for _ in range(300):
            data = [rng.choices(['q', 'r', ' ', '🐈', '界', 'abc', ''], k=rng.randint(32,150))
                    for i in range(8)]
            self.assertEqual(m.render(data), reference(data, '', '\n'))

    def test_original_order(self):
        log = []
        class Row(list):
            def __iter__(self):
                log.append('iter')
                return super().__iter__()
        class S(str):
            def rstrip(self):
                raise AssertionError
        m, hits = compile_module(expr.replace('in rows]', 'in rows()]'), 'test')
        self.assertEqual(len(hits),1)
        def produce():
            log.append('produce')
            return [Row(['a ']), ['b', 4], Row(['late'])]
        with self.assertRaisesRegex(TypeError, 'sequence item 1'):
            m.render(produce)
        self.assertEqual(log,['produce','iter'])
        self.assertIsNone(attempt([[S('x')]], '', ''))
        self.assertEqual(m.render(lambda: iter([[S('x')], iter(['z '])])), 'x\nz')

    def test_scope(self):
        for changed in (expr.replace('rstrip()', 'rstrip("x")'),
                        expr.replace(' in rows]', ' in rows if x]'),
                        expr.replace('join(x)', 'join(rows)'),
                        expr.replace('[\'\'.join', '(\'\'.join').replace('rows]', 'rows)')):
            self.assertEqual(compile_module(changed, 'test')[1], [])

    def test_chart(self):
        src = Path(asciichartpy.__file__).read_text()
        m, hits = compile_module(src, 'chart')
        self.assertEqual(len(hits), 1)
        for height in (1,5,20,50):
            for data in ([1,1,1], [1,2,-4], [1,float('nan'),3]):
                for flags in ({}, {'colors':[asciichartpy.red]}, {'format':'🐈{:4.1f}'}):
                    cfg = dict(flags,height=height)
                    self.assertEqual(m.plot(data,cfg),asciichartpy.plot(data,cfg))


if __name__=='__main__':
    unittest.main()
