import math
import random
import struct
import sys
import unittest
import markupsafe
from rich.control import strip_control_codes

import consumers as c
from _properties import excludes, policy, translator


class Policies(unittest.TestCase):
    def test_bound_translation(self):
        with self.assertRaises(TypeError):
            translator(len,{})
        table = {7:None}
        apply = translator(c.controls,table)
        self.assertEqual(apply('a\ab'), 'ab')
        table[ord('🐈')] = 'cat'
        self.assertEqual(apply('🐈'), 'cat')
        table[97] = 2**24
        with self.assertRaises(ValueError):
            apply('a')
        class S(str):
            def translate(self,t):
                return t
        self.assertIs(apply(S('a')),table)
        class D(dict):
            def __missing__(self,key):
                return 'x'
        self.assertEqual(translator(c.controls,D())('abc'),'xxx')
        rng = random.Random(10)
        for _ in range(1000):
            s = ''.join(rng.choices('a\a\b\v\f\r\x1b🐈界é\0\ud800',k=rng.randrange(80)))
            self.assertEqual(c.translate(s),strip_control_codes(s))

    def test_ascii(self):
        for i in range(128):
            accepts = policy(chr(i))
            for j in range(128):
                for prefix in ('', 'é', '界', '🐈'):
                    self.assertEqual(accepts(prefix+chr(j)), i != j)
        for arg in (None, b'x', '界'):
            with self.assertRaises(ValueError):
                policy(arg)
        self.assertFalse(excludes(len, '', [], []))
        with self.assertRaises(TypeError):
            c.html()

    def test_producers(self):
        rng = random.Random(9)
        values = [None, True, False, 0, -79, 999, math.nan, -math.inf, -0.0,
                  5e-324, sys.float_info.max]
        values.extend(struct.unpack('d', rng.randbytes(8))[0] for _ in range(2000))
        checks = {chr(i):policy(chr(i)) for i in range(128)}
        for x in values:
            for ch in set(str(x)):
                self.assertFalse(checks[ch](x))
            self.assertTrue(c.html(x))
        self.assertFalse(c.html(10**100))
        self.assertFalse(c.html(object()))
        self.assertFalse(c.html([1,2]))
        class N(int):
            def __str__(self):
                return '<'
        self.assertFalse(c.html(N(2)))
        self.assertEqual(c.escape(N(2)), '&lt;')

    def test_composition(self):
        rng = random.Random(4)
        for reject in ('&<>"\'', '\x1b\n', '0', 'e', ' ', '\0'):
            p = policy(reject)
            for _ in range(250):
                row = rng.choices([False, 1.2, 0, -3, '😺', '\0', '<', 'e', 'a\n'],k=rng.randrange(7))
                sep = rng.choice([' ', '&', '❤️', ''])
                fill = rng.choice([' ', '0', '<', '猫'])
                w = rng.randrange(6)
                args = sep, [], [row], w, fill
                self.assertEqual(excludes(p,*args),excludes(reject,*args))
                if excludes(p,*args):
                    text = sep.join(str(x).rjust(w,fill) for x in row)
                    self.assertTrue(set(reject).isdisjoint(text))
        self.assertFalse(excludes(c.html,'&',[None],[[2]]))
        self.assertFalse(excludes(c.html,'',[],[['x']],2,'>'))

    def test_html(self):
        for v in [1,1.0,None,True,False,'&<>\'"',markupsafe.Markup('<b>'),
                  '🐈\0\ud800','x\n','&amp;',object(), 10**100]:
            result = c.escape(v)
            self.assertIs(type(result),markupsafe.Markup)
            self.assertEqual(result,markupsafe.escape(v))
        log = []
        class Custom(str):
            def __html__(self):
                log.append(1)
                return '<b>'
        self.assertEqual(c.escape(Custom('abc')), '<b>')
        self.assertEqual(log,[1])
        class Bad:
            def __str__(self):
                raise RuntimeError('stop')
        with self.assertRaisesRegex(RuntimeError,'stop'):
            c.escape(Bad())

    def test_translation(self):
        for i in range(256):
            text = '猫'+chr(i)+'🐈'
            self.assertEqual(c.strip(text),strip_control_codes(text))
        table = {7:None}
        self.assertTrue(c.controls('abc',table))
        table[97] = 'A'
        self.assertFalse(c.controls('abc',table))
        self.assertEqual(c.strip('abc',table),'Abc')
        for key in (10**100, -1, 256, 'a', True):
            self.assertFalse(c.controls('',{key:None}))
        class D(dict):
            def __missing__(self,k):
                return 'x'
        self.assertEqual(c.strip('abc',D()),'xxx')
        class S(str):
            def translate(self,table):
                return 'custom'
        self.assertEqual(c.strip(S('x')), 'custom')


if __name__ == '__main__':
    unittest.main()
