"""Boundary tests independent of Weave's conversion and rational fallback."""
from decimal import Decimal as D, localcontext
import json
import math
import random
import struct
import sys

from arrays import Matrix, project

sources = ('csv',) if sys.argv[1] == 'portable' else ('csv','json')
rng = random.Random(167)
p = project(('x','text','x'))
witness = '1.000000059604644775390625000001'
assert struct.pack('f', float(witness)) == struct.pack('f', 1.0)


def unpack(bits, size):
    return struct.unpack('=f' if size == 4 else '=d', bits.to_bytes(size,sys.byteorder))[0]


def boundary(size):
    hi = 0x7f7fffff if size == 4 else 0x7fefffffffffffff
    one = 0x3f800000 if size == 4 else 0x3ff0000000000000
    normal = 1 << (23 if size == 4 else 52)
    tokens, expected, old_wrong = [], bytearray(), 0
    for bits in [0,1,normal-1,normal,one-1,one,one+1,hi-1] + [rng.randrange(hi) for _ in range(300)]:
        a,b = D(unpack(bits,size)),D(unpack(bits+1,size))
        mid = (a+b)/2
        for delta in (-1,0,1):
            x = mid + (b-a)*D('1e-25')*delta
            k = bits + int(delta > 0 or (delta == 0 and bits & 1))
            for sign in (0,1):
                token = str(-x if sign else x)
                raw = (k | (sign << (8*size-1))).to_bytes(size,sys.byteorder)
                if size == 4:
                    old_wrong += struct.pack('f',float(token)) != raw
                tokens.append(token)
                expected.extend(raw)
    for source in sources:
        f = Matrix(p,source,'float%d'%(8*size))
        def doc(vals):
            if source == 'csv':
                return 'x\n'+'\n'.join(vals)
            return '['+','.join('{"x":'+v+'}' for v in vals)+']'
        data = doc(tokens)
        assert bytes(f.buffer(data)) == expected
        assert bytes(f.reference(data)) == expected
        short = [i for i,v in enumerate(tokens) if len(v) <= 127]
        assert f.native(doc([tokens[i] for i in short])) == b''.join(
            expected[i*size:(i+1)*size] for i in short)
    print(size*8, 'bits',len(tokens),'boundary tokens,',len(short),'native per source,',
          old_wrong if size==4 else 'n/a','binary64 narrowing discrepancies')


def nearest(x,size):
    if size == 8:
        return struct.pack('d', float(x))
    # An approximate binary32 locates adjacent candidates. Choose by exact
    # decimal distance with an even low bit at a tie. Test range is finite.
    approximate = struct.unpack('I',struct.pack('f',float(abs(x))))[0]
    near = range(max(0, approximate-1), approximate+2)
    best = min(near, key=lambda i:(abs(D(unpack(i,4))-abs(x)), i&1))
    return struct.pack('I', best | (int(x.is_signed())<<31))


def arithmetic(size):
    bits = 23 if size == 4 else 52
    eps = D(2)**-bits
    scale, bias = str(1+eps), '-1'
    first = str(1-eps)
    vals = [first] + [str(rng.randint(-10**16,10**16))+'e'+str(rng.randint(-32,8))
                      for _ in range(2000)]
    expected = bytearray()
    for token in vals:
        raw = nearest(D(token),size)
        x = D(struct.unpack('f' if size==4 else 'd',raw)[0])
        expected.extend(nearest(x.fma(1+eps,D(-1)),size))
        expected.extend(raw)
    for src in sources:
        proj = project(('v','text','x'),('plain','text','x'),where='ok')
        f = Matrix(proj,src,'float%d'%(8*size),affine={'v':(scale,bias)})
        doc = ('ok,x\n0,ignored\n'+''.join('1,'+v+'\n' for v in vals) if src=='csv'
               else '[{"ok":0,"x":"ignored"},'+','.join('{"x":'+v+',"ok":1}' for v in vals)+']')
        got = f.native(doc)
        assert got == expected and bytes(f.reference(doc)) == expected
        assert struct.unpack_from('f' if size==4 else 'd',got)[0] == -2.0**(-2*bits)
        # Force fallback and preserve the original unquoted JSON numeric token.
        alt = ('ok,x\n1,'+witness+'\n1,1_0' if src=='csv'
               else '[{"ok":1,"x":'+witness+'},{"x":"1_0","ok":1}]')
        assert f.native(alt) is NotImplemented
        assert bytes(f.buffer(alt))[size:2*size] == nearest(D(witness),size)
    print(size*8, 'bits',len(vals),'affine pairs per source passed')


with localcontext() as ctx:
    ctx.prec = 2200
    for size in (4,8):
        boundary(size)
        arithmetic(size)

for dtype in ('float32','float64'):
    f = Matrix(p,dtype=dtype,affine={'x':('2','-0')})
    for token in ('-0','1e999','-1e999','-1e-900','nan'):
        doc = 'x\n'+token
        assert f.native(doc) == bytes(f.reference(doc))
    for token in ('0x1p0','nan(1)','1\x00','junk'):
        try:
            f.buffer('x\n'+token)
        except ValueError:
            continue
        raise AssertionError(token)
    for params in ({'bad':(1,2)}, {'x':(1,)}, {'x':('inf',0)}):
        try:
            Matrix(p,dtype=dtype,affine=params)
        except ValueError:
            continue
        raise AssertionError(params)
    for params in [(), (1,), ((1.,float('inf')),)]:
        f.spec = (*f.spec[:4],params)
        try:
            f.native('x\n1')
        except ValueError:
            continue
        raise AssertionError(params)

f = Matrix(project(('v','int','n')),dtype='float32')
n = 2**58 + 2**34 + 1
assert f.native('n\n'+str(n)) == struct.pack('f',2**58+2**35)
print('integer midpoint, malformed, signed zero, overflow and NaN checks passed')

# repr of the exact threshold is slightly smaller than the threshold.
threshold = float.fromhex('0x1.ffffffp127')
assert D(repr(threshold)) < D(threshold)
for src in sources:
    f = Matrix(p, src, 'float32')
    for token, result in [(str(int(threshold)), math.inf),
                          (repr(threshold), float.fromhex('0x1.fffffep127'))]:
        doc = 'x\n'+token if src == 'csv' else '[{"x":'+token+'.0}]' if 'e' not in token else '[{"x":'+token+'}]'
        assert f.native(doc) == struct.pack('f', result)
        assert bytes(f.reference(doc)) == struct.pack('f', result)

tokens = []
for places in range(1,12):
    for n in [0,1,2**24-1,2**24,2**24+1,10**15-1]+[rng.randrange(10**15) for _ in range(1500)]:
        digits = str(n).zfill(places+1)
        tokens.append(('-' if n%2 else '') + digits[:-places]+'.'+digits[-places:])
doc = 'x\n'+'\n'.join(tokens)
f = Matrix(p,dtype='float32')
assert f.native(doc) == b''.join(nearest(D(v),4) for v in tokens)
print(len(tokens), 'fixed-point conversions matched decimal distance oracle')

tokens = [str(rng.randint(1,10**15-1))+'e'+str(e)
          for e in range(-20,21) for _ in range(300)]
tokens += ['1e-18','1.00000000000001e-4','0e18','1e+18','-7e-18','2.5E+002']
f = Matrix(p,dtype='float32')
assert f.native('x\n'+'\n'.join(tokens)) == b''.join(nearest(D(v),4) for v in tokens)
for bad in ['1e','1e+','1e-','1e2e3','0.3e--12','e0','1e+12.0']:
    assert f.native('x\n'+bad) is NotImplemented
print(len(tokens), 'exponent conversions matched decimal distance oracle')
