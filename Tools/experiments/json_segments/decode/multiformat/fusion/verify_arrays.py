import gc
import json
import math
import struct
import sys
from arrays import Matrix, project

portable = sys.argv[1] == 'portable'
if portable:
    import numpy as np
sources = ('csv',) if portable else ('csv', 'json')
types = ('float32','float64')
p = project(('x','text','a'), ('y','text','b'), ('score','int','units*price'),
            ('again','text','a'), where='keep')
jobs = {(s,t): Matrix(p,s,t,missing='nan') for s in sources for t in types}
checks = 0
for line in sys.stdin:
    fields = json.loads(line)
    for (s,t), job in jobs.items():
        doc = fields[sources.index(s)]
        data = job.native(doc)
        expected = bytes.fromhex(fields[2+types.index(t)])
        assert type(data) is bytearray and data == expected, (s,t,checks)
        assert bytes(job.reference(doc)) == expected
        if portable:
            x = job.view(data)
            assert x.shape == (80,4) and x.dtype == t
            assert x.flags.c_contiguous and x.flags.aligned and x.flags.writeable
            view = np.frombuffer(data, dtype=t)
            assert np.shares_memory(view, x)
            x[0,0] = 99
            assert view[0] == 99
            del view, data
            assert x[0,0] == 99
        checks += 1
assert checks == 120 * len(jobs)
print(checks, 'matrices matched corrected oracle bytes', checks*80*4, 'elements')

p = project(('x', 'text', 'x'), where='keep')
for t in types:
    f = Matrix(p, dtype=t)
    assert len(f.native('keep,x\n0,invalid\n')) == 0
    assert f.native('keep,x\n1,1_234\n') is NotImplemented
    assert f.buffer('keep,x\n1,1_234\n')[0] == 1234
    for bad in ('', '1.2.3', '2\x00', 'not-a-number', '1e'):
        try:
            f.buffer('keep,x\n1,'+bad+'\n')
        except ValueError:
            pass
        else:
            raise AssertionError(bad)
    for val in ('1e309', '-1e-500', '1e39', 'Inf', '-inf', 'NaN', ' 1 ', '３.２'):
        doc = 'keep,x\n1,'+val
        assert bytes(f.buffer(doc)) == bytes(f.reference(doc)), val
    if t == 'float32':
        mid = float.fromhex('0x1.ffffffp127')
        for v in (math.nextafter(mid, 0), mid, -mid, -math.nextafter(mid, 0)):
            doc = 'keep,x\n1,' + str(int(v))
            expected = math.inf if abs(v) >= mid else float.fromhex('0x1.fffffep127')
            assert f.native(doc) == struct.pack('f', math.copysign(expected, v))
            assert bytes(f.buffer(doc)) == bytes(f.reference(doc))
    data = f.native('keep,x\n1,1.25\n'+'1,2.0\n'*10000)
    assert len(data) == 10001*f.item
    if portable:
        x = f('keep,x\n1,-0.0')
        gc.collect()
        assert np.signbit(x[0,0]) and x.shape == (1,1)
        assert f('keep,x\n').shape == (0,1)
        assert f('keep,x\n1,2.0')[0,0] == 2
    else:
        g = Matrix(p,'json',t,missing='nan')
        for token in ('-0', '-0.0', '"-0"', '1.2345', 'null', '""', '"1e-15"'):
            doc = '[{"keep":0,"x":"bad","x":'+token+',"keep":1}]'
            assert g.native(doc) == bytes(g.reference(doc)), token
        for token in ('true','"\\u0031"', '"３"', '123456789012345678901234'):
            doc = '[{"x":'+token+',"keep":true}]'
            assert bytes(g.buffer(doc)) == bytes(g.reference(doc)), token
        for doc in ['[{"keep":0,"x":"\\q"}]', '[{"keep":1}]', '[{"keep":0}]x']:
            try:
                g.buffer(doc)
            except (KeyError, json.JSONDecodeError):
                pass
            else:
                raise AssertionError(doc)
    for code in (b'', b'\x06', b'\x06\xff', b'\x07\xff', b'\x08\x00'):
        test = Matrix(p, dtype=t)
        test.spec = (('x',),code,4,0,(None,))
        try:
            test.native('keep,x\n1,1')
        except ValueError:
            continue
        raise AssertionError(code)
print('lifetime, zero rows, conversions, malformed inputs and replay passed')
