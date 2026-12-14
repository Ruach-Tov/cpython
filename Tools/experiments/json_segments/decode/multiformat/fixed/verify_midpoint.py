"""Hit ambiguous binary64 estimates with short tokens on the native path."""
from fractions import Fraction
import random
import struct
import sys
from arrays import Matrix, project
from precision import convert

sources = ('csv',) if sys.argv[1] == 'portable' else ('csv','json')
tokens = []
expected = bytearray()
unsafe = 0
# In [1,2) the midpoints are 1+k/2**24 for odd k. Select those
# close enough to a multiple of 10**-14 to round onto the midpoint.
for k in range(1, 1 << 16, 2):
    mid = Fraction((1 << 24)+k, 1 << 24)
    numerator = round(mid*10**14)
    exact = Fraction(numerator,10**14)
    if float(exact) != mid:
        continue
    assert exact != mid
    bits = 0x3f800000 + k//2 + int(exact > mid)
    for sign in (0,1):
        digits = str(numerator)
        token = '-'*sign + digits[0]+'.'+digits[1:]
        answer = struct.pack('I',bits | (sign << 31))
        unsafe += struct.pack('f',float(token)) != answer
        tokens.append(token)
        expected.extend(answer)
assert 0 < unsafe < len(tokens)
print(len(tokens), 'false ties,', unsafe, 'would fail with unguarded narrowing')

# True ties of both parities, plus large expanded integers, fractions,
# and scientific notation across the entire bounded exponent range.
rng = random.Random(233)
for token in ['16777217','16777219','-16777217','999999999999999e3','1e-18',
              '0','-0.0','3.125','1.23456789012345e-4','1.00004643201828']:
    tokens.append(token)
for e in range(-18,19):
    for _ in range(200):
        digits = max(1,min(15,18-max(0,e)))
        tokens.append(str(rng.randrange(1,10**digits))+'e'+str(e))
for token in tokens[len(expected)//4:]:
    expected.extend(struct.pack('f',convert(token,4)))
for source in sources:
    f = Matrix(project(('x','text','x')),source,'float32')
    text = 'x\n'+'\n'.join(tokens) if source=='csv' else '[{"x":'+'},{"x":'.join(tokens)+'}]'
    assert f.native(text) == expected
    assert bytes(f.reference(text)) == expected
    print(source, len(tokens), 'direct-rounding checks passed')

# The next-column cursor must follow the last duplicate header and
# restart on each row even if the prior row was truncated or rejected.
for cols in (1, 4, 32):
    names = ['f%d'%i for i in range(cols)]
    order = names.copy()
    rng.shuffle(order)
    f = Matrix(project(*[(k,'text',k) for k in names],where='keep'),dtype='float32')
    header = ['keep','f0','skip'] + order
    doc = ','.join(header)+'\n0\n1,bad,0,'+','.join(k[1:] for k in order)+'\n'
    assert f.native(doc) == struct.pack('f'*cols,*range(cols))
    assert f.native(doc+'1\n') is NotImplemented
f = Matrix(project(('x','int','a*b')),dtype='float32')
assert f.native('a,b\n3,4') == struct.pack('f',12)
print('CSV column cursor tests passed')
