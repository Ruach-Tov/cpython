import random
import sys
import unittest

import _properties as p
import consumers


class CopyTests(unittest.TestCase):
    def check(self, sep, values, policies):
        expected = sep.join(map(str,values))
        plans = [make(sep,values) for make in (p.fused,p.portable,p.separate)]
        for plan in plans:
            self.assertTrue(plan.rendered)
            self.assertIs(type(str(plan)),str)
            self.assertEqual(str(plan),expected)
        for reject in policies:
            q = p.policy(reject)
            clean = set(reject).isdisjoint(expected)
            self.assertEqual(p.scan(q,expected),clean)
            self.assertEqual(p.one_policy(sep,values,q),(clean,expected))
            self.assertEqual(p.adaptive(sep,values,q),(clean,expected))
            for plan in plans:
                self.assertEqual(q(plan),clean)

    def test_boundaries(self):
        for size in (0,1,7,8,9,31,32,63,64,65,71,72,127,128,129,4095,4096,4097):
            for x in ('a','é','界','🐈','\x00','\ud800'):
                self.check(x*size, ('',x*size+'z','a'*size,''),
                           ['','\0','a','z','x','&<>'])
        for i in range(256):
            text = chr(i)*135
            self.check('',(text,''),
                       [chr(i&127), chr((i+1)&127), chr(i%64), chr(64+i%64)])

    def test_dispatch(self):
        for n in (1023,1024,1025,2047,2048,2049,4096):
            for count in (1,2,3,4,8,9):
                for c in ("x","a","é","界"):
                    self.check(" ",(c+"a"*(n-1),)+("b",)*(count-1),["x","b","a"," "])
            self.check("x"*n, ("a","b"),["x","a","z"])

    def test_exact(self):
        ascii_sets = list(map(chr, range(128)))
        for fields in ((),('',),('',''),('a',), (1.25, False, None), ('x'*512, 'é'),
                       ('x'*64, '🐈'), ('\udfff',1,'🐈'), (p.defer(' ',(7,8)), 9)):
            self.check('~', fields, ascii_sets)
        child = p.fused('&',(1.25,))
        self.assertTrue(p.policy('e')(child))
        self.assertTrue(p.policy('&')(p.defer(' ',(child,123))))
        self.assertEqual(consumers.translate(p.fused('',('a','\rb'))),'ab')
        self.assertEqual(consumers.escape(p.fused('',('a','&b'))),'a&amp;b')

    def test_random(self):
        rng = random.Random(83)
        for _ in range(1000):
            chars = ''.join(map(chr,range(rng.choice([128,256])))) + rng.choice(['','','界','🐈'])
            def text():
                return ''.join(rng.choices(chars,k=rng.randrange(160)))
            self.check(text(), tuple(text() for _ in range(rng.randrange(6))),
                       [chr(rng.randrange(128)) for _ in range(5)])

    def test_order_and_guards(self):
        log = []
        class S(str):
            pass
        class Value:
            def __init__(self,n):
                self.n = n
            def __str__(self):
                log.append(self.n)
                if self.n==2:
                    raise ValueError('stop')
                return S('123')
        q = p.policy('z')
        for make in (p.fused,p.separate,p.portable,lambda s,x:p.one_policy(s,x,q)):
            log.clear()
            with self.assertRaisesRegex(ValueError,'stop'):
                make(' ',tuple(map(Value,range(4))))
            self.assertEqual(log,[0,1,2])
            with self.assertRaises(TypeError):
                make(' ',[])
        self.check(' ',(Value(1),),['1','x'])
        with self.assertRaises(TypeError):
            p.one_policy('',(),len)
        with self.assertRaises(TypeError):
            p.scan(q,S('x'))

    def test_ownership(self):
        text = 'z'*random.randrange(150,200)
        refs = sys.getrefcount(text)
        plan = p.fused('',(text,'y'))
        self.assertEqual(sys.getrefcount(text),refs)
        self.assertEqual(str(plan),text+'y')
        del plan
        self.assertEqual(sys.getrefcount(text),refs)
