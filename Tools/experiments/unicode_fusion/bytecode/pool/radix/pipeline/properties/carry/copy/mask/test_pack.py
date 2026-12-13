import gc
import random
import sys
import unittest

import _properties as p
from pack_cases import rules, modes, reference


class Packed(unittest.TestCase):
    def test_remaining(self):
        # A quote sets HTML, JSON and CSV bits. Only ESC remains.
        for size in (255,256,257,2047,2048,2049,4096):
            for offset in (1,63,64,65,127,128,191,192,size-1):
                text = '"'+('é'*(offset-1))+'\x1b'+'a'*(size-offset-1)
                self.check('', (text,'x'), rules[:4])
                self.check('', (text,), rules[:4])
                self.check('', ('"',text), rules[:4])
            self.check('', ('"'+'\x9b'*size,'x'), rules[:4])
            self.check('', ('&'+'x'*63+'\\'+'x'*63+','+'x'*size,), rules[:4])
            self.check('', ('a'*size+'z','x'), ('', 'az'))
            for bit in range(8):
                sets = ['a']*8
                sets[bit] = '\0'
                self.check('', ('a'*size+'\0','x'),sets)
                self.check('', ('a'*size,'x'),sets)
                sets[bit] = 'xy'
                self.check('', ('a'*size+'y','x'),sets)

    def check(self, sep, fields, sets=rules):
        expected = reference(sep,fields,sets)
        policies = tuple(map(p.policy,sets))
        for mode in (*modes, 'probe', 'retire', 'dispatch'):
            bits,text = p.pack(policies, mode)(sep,fields)
            self.assertIs(type(text),str)
            self.assertEqual((bits,text),expected,mode)

    def test_bits(self):
        self.check('',('',))
        self.check('x',())
        self.check('&',('x',))
        self.check('&',('x','x'))
        self.check('',('x'*4096,':'))
        compiled = p.pack(tuple(map(p.policy,rules)))
        self.assertEqual(compiled('',('"',))[0],0b1011)
        self.assertEqual(compiled('',(':',))[0],128)
        self.assertEqual(compiled('',('"\x1b\t%=:',))[0],255)
        self.assertEqual(compiled('',('clean',))[0],0)
        self.check(',', ('foo','bar'), ('',',',',','r','',',','o',','))
        for i in range(256):
            c = chr(i)
            self.check('',(c*129,' '),tuple(chr((i+j)%128) for j in range(8)))

    def test_lanes(self):
        for n in (0,1,7,63,64,65,127,128,129,2047,2048,2049,4096):
            for i in range(min(n,64)):
                self.check(' ',('x'*i+':'+'x'*(n-i-1),'tail'))
            self.check('x'*n+':', ('',''))
            self.check('', ('"\x1b\t%=:', 'a'*n, '🐈'))
            self.check('', ('a'*n+'\0', '\ud800', '界'))
            self.check('', ('a'*n+'\0', 'ß', '🙂'))

    def test_early_exit(self):
        for size in (2047,2048,2049,65536):
            for first in ("\x1b", "\x1b\t%=:","é"):
                self.check("",('"',first+"a"*size+"%"))
                self.check(":",(first+"b"*size,'"'))
            self.check("",('"\x1b\t%=:x'+"w"*size,"tail"))

    def test_random(self):
        rng = random.Random(812)
        for _ in range(1500):
            chars = ''.join(map(chr,range(rng.choice([128,256]))))+rng.choice(['','','猫🐈'])
            sets = tuple(''.join(chr(rng.randrange(128)) for _ in range(rng.randrange(16)))
                         for _ in range(rng.randrange(1,9)))
            def text():
                return ''.join(rng.choices(chars,k=rng.randrange(180)))
            self.check(text(),tuple(text() for _ in range(rng.randrange(7))),sets)

    def test_guards(self):
        q = p.policy('x')
        for bad in ((),(q,)*9, [q]):
            with self.assertRaises(ValueError):
                p.pack(bad)
        with self.assertRaises(ValueError):
            p.pack((q,), 'bogus')
        with self.assertRaises(TypeError):
            p.pack((q,len))
        run = p.pack((q,))
        for bad in [('',[]),(None,()),('',),()]:
            with self.assertRaises(TypeError):
                run(*bad)

    def test_lifetime_and_order(self):
        log = []
        class S(str):
            pass
        class Value:
            def __init__(self,i):
                self.i = i
            def __str__(self):
                log.append(self.i)
                if self.i == 2:
                    raise ValueError('stop')
                return S('x')
        q = p.policy('x')
        before = sys.getrefcount(q)
        for mode in (*modes, 'probe', 'retire', 'dispatch'):
            run = p.pack((q,q),mode)
            self.assertEqual(run('',(Value(0),)),(3,'x'))
            log.clear()
            with self.assertRaisesRegex(ValueError,'stop'):
                run('',tuple(map(Value,range(4))))
            self.assertEqual(log,[0,1,2])
            del run
        gc.collect()
        self.assertEqual(sys.getrefcount(q),before)
        self.check(' ', (None, 9.125, True, p.defer('&',('a','b'))))


if __name__ == '__main__':
    unittest.main()
