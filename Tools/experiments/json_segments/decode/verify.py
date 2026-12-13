"""Run in two processes. Compare result representations and error details."""
import _json
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import unittest

variant = os.environ['VARIANT']
assert Path(_json.__file__).resolve() == Path(__file__).resolve().parent/variant/'_json.so'
assert type(json._default_decoder.scan_once) is _json.make_scanner


class Tests(unittest.TestCase):
    def test_bounds(self):
        for n in [0,1,2,255,256,257,2**30,2**31,2**63,2**64,10**19,10**61,10**62,10**63,10**64,10**100]:
            for x in (n-1,n,n+1,-n-1,-n,-n+1):
                for prefix in ('x','é','猫','🐈'):
                    v = json.loads(f'["{prefix}",{x}]')[1]
                    self.assertIs(type(v),int)
                    self.assertEqual(x,v)
        self.assertEqual(json.loads(b'-0'),0)
        self.assertEqual(json.loads('-0.0').hex(),(-0.0).hex())

    def test_hooks(self):
        log=[]
        def save(s):
            log.append(s)
            return s
        text='{"x":-0,"x":123,"v":1.0e+07,"w":-9223372036854775809}'
        out = json.loads(text,parse_int=save,parse_float=save,object_pairs_hook=list)
        self.assertEqual(log,['-0','123','1.0e+07','-9223372036854775809'])
        self.assertEqual(out,list(zip(['x','x','v','w'],log)))
        self.assertEqual(json.loads(text)['x'],123)
        self.assertEqual(json.loads('[1,2]',array_hook=tuple),(1,2))
        def fail(s):
            raise RuntimeError(s)
        with self.assertRaisesRegex(RuntimeError,'-0'):
            json.loads('[-0]',parse_int=fail)

    def test_limit(self):
        before = sys.get_int_max_str_digits()
        try:
            sys.set_int_max_str_digits(640)
            self.assertEqual(json.loads('9'*640),10**640-1)
            with self.assertRaises(ValueError):
                json.loads('-'+'9'*641)
            self.assertEqual(json.loads('9'*641,parse_int=str),'9'*641)
        finally:
            sys.set_int_max_str_digits(before)

    def test_backtracking(self):
        for s,i in [('1e',1),('-0E+',2),('0.',1),('-01',2),('123a',3),('1.1e-',3)]:
            with self.assertRaises(json.JSONDecodeError) as e:
                json.loads(s)
            self.assertEqual(e.exception.pos,i)
            self.assertEqual(json.JSONDecoder().raw_decode(s)[1],i)


def differential():
    rng = random.Random(391)
    h = hashlib.sha256()
    dec = json.JSONDecoder()
    for i in range(50000):
        x = str(rng.randrange(10**rng.randrange(1,50)))
        if i%2:
            x = '-'+x
        if i%3==0:
            x += rng.choice(['.5','e17','E-11','.1e-120','e+309','e-999','e','e+','.', 'a','\0','９'])
        if i%5==0:
            x = ''.join(rng.choices('+-eE.0123456789,] \n🐈',k=rng.randrange(22)))
        pre = rng.choice(['', 'é','漢','🐈'])
        for call in (lambda:dec.raw_decode(pre+x,len(pre)),
                     lambda:json.loads('["'+pre+'",'+x+']'),
                     lambda:json.loads(x,parse_int=str,parse_float=str)):
            try:
                result = ('ok',call())
            except json.JSONDecodeError as e:
                result = ('err',e.msg,e.pos,e.lineno,e.colno)
            except ValueError as e:
                result = ('value',str(e))
            h.update((repr(result)+'\n').encode())
    print(h.hexdigest())


if __name__=='__main__':
    result = unittest.main(exit=False)
    if not result.result.wasSuccessful():
        sys.exit(1)
    differential()
