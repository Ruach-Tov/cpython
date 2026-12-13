import gc
import random
import struct
import sys
import unittest

import markupsafe
from rich.control import strip_control_codes

import consumers
from _properties import defer, eager, policy, translator


class Carry(unittest.TestCase):
    def test_before_render(self):
        a = defer('&',(1,))
        b = defer(' ', (a, 'Café 🐈', -0.0, False, None))
        self.assertTrue(consumers.html(b))
        self.assertTrue(consumers.controls(b, consumers._default_table))
        self.assertFalse(policy('e')(b))
        self.assertFalse(a.rendered)
        self.assertFalse(b.rendered)
        self.assertEqual(str(b), '1 Café 🐈 -0.0 False None')
        self.assertTrue(a.rendered)
        self.assertTrue(b.rendered)
        self.assertIs(str(b), str(b))
        self.assertFalse(consumers.html(defer('&',(a,b))))
        self.assertTrue(consumers.html(defer('&',())))
        self.assertFalse(policy('e')(defer('',(1.25,))))
        self.assertTrue(policy('e')('1.25'))

    def test_consumers(self):
        for v in ('', '<a>', '"', '🐈', '\ud800', '\x00', '\r', True, None, 1.2):
            row = defer(' ',(v, 5))
            raw = str(v)+' 5'
            escaped = consumers.escape(row)
            self.assertIs(type(escaped),markupsafe.Markup)
            self.assertEqual(escaped,markupsafe.escape(raw))
            self.assertEqual(consumers.translate(row),strip_control_codes(raw))
        table = {7:None}
        apply = translator(consumers.controls,table)
        x = defer('',('xy',))
        self.assertEqual(apply(x),'xy')
        table[ord('x')] = 'new'
        self.assertFalse(consumers.controls(x,table))
        self.assertEqual(apply(x),'newy')
        class D(dict):
            def __missing__(self,k):
                return '!'
        self.assertEqual(translator(consumers.controls,D())(x),'!!')

    def test_differential(self):
        rng = random.Random(11)
        fields = [None, True, False, 0, -2**31, sys.maxsize, '🐈', 'a\0', '\ud800',
                  float('inf'), float('nan'), 5e-324, -0.0]
        checks = [policy(chr(i)) for i in range(128)]
        for _ in range(1500):
            sep = rng.choice(['','\t','&','猫',chr(rng.randrange(128))])
            xs = tuple(rng.choices(fields,k=rng.randrange(7))) + (
                struct.unpack('d',rng.randbytes(8))[0], chr(rng.randrange(128)))
            expected = sep.join(map(str,xs))
            mid = rng.randrange(1,len(xs)+1)
            child = defer(sep,xs[:mid])
            plan = defer(sep,(child,*xs[mid:]))
            for ch in set(expected):
                if ord(ch)<128:
                    self.assertFalse(checks[ord(ch)](plan))
            self.assertFalse(plan.rendered)
            self.assertFalse(child.rendered)
            self.assertEqual(str(plan),expected)
            self.assertEqual(eager(sep,xs),expected)

    def test_guards(self):
        class S(str):
            def __str__(self):
                raise RuntimeError('conversion')
        for x in (S('xyz'), [], {}, object(), 1<<128):
            self.assertIsNone(defer('',(x,)))
        with self.assertRaises(RuntimeError):
            eager('',(S('xyz'),))
        for args in [(S(''),()), ('',[]), ()]:
            with self.assertRaises(TypeError):
                defer(*args)
        x = defer('',())
        with self.assertRaises(TypeError):
            type(x)()
        with self.assertRaises(AttributeError):
            x.rendered = True
        for _ in range(31):
            x = defer('',(x,))
        self.assertIsNone(defer('',(x,)))
        self.assertEqual(str(x),'')

    def test_lifetime(self):
        s = 'x' * random.randrange(700,800)
        before = sys.getrefcount(s)
        for _ in range(1000):
            x = defer('',(s,1))
            outer = defer(' ',(x,x))
            del x
            self.assertEqual(str(outer),s+'1 '+s+'1')
            del outer
        gc.collect()
        self.assertEqual(sys.getrefcount(s), before)


if __name__=='__main__':
    unittest.main()
