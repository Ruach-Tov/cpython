from contextlib import redirect_stderr
import csv
import ctypes
from fractions import Fraction
import io
import json
import math
import random
import subprocess
import sys
from unittest import TestCase
import weave
from numeric_plan import decimal_token

raises = TestCase().assertRaises
def plan(policy='preserve', dest='str', expr='float(x)'):
    return weave.compile_numeric(expr, policy=policy, destination=dest)

lex = plan()
assert plan(expr="str(float(x))")({"x":"1.2300"}) == "1.2300"
js = plan(dest='json')
line = plan(dest='csv')
ordinary = plan('python')
diag = plan('diagnose')
for s in ['1.2300', '1e3', '-0', '1000', '0.10000000000000001',
          '9007199254740993', ' +01_0. ', '.123', '١٢.٣', '\u2003-0.0\t',
          '1e-500', '1e500', '-1.2e-0_1', '+00.0000000000001']:
    row = dict(x=s)
    assert lex(row) == s
    assert next(csv.reader(io.StringIO(line(row)))) == [s]
    assert type(json.loads(js(row))) is float
    assert Fraction(js(row)) == Fraction(s.strip())
    with redirect_stderr(io.StringIO()):
        assert diag(row) == ordinary(row) == str(float(s))
assert js(dict(x='1000')) == '1000.0'
assert js(dict(x='1e3')) == '1e3'
assert js(dict(x='1.2300')) == '1.2300'
assert plan('exact','float64')({'x':'-0'}).hex() == (-0.).hex()
for token in ['','.', '1e', '1_','1e.2','0x10','1\x00','\x1c1','--5', '²','1__2','1,2']:
    for mode in ('python','preserve','diagnose','exact'):
        with raises(ValueError):
            plan(mode)({'x':token})
for s in ['nan', '-Infinity', 'inf']:
    assert lex(dict(x=s)) == str(float(s))
    with raises(ValueError):
        js(dict(x=s))
    with raises(ValueError):
        plan('exact')(dict(x=s))
for bad in ['float(x.real)', 'float(f())', 'float(x)**float(y)', 'x', 'float(123)']:
    with raises(ValueError):
        plan(expr=bad)
class Token(str):
    def __float__(self):
        raise AssertionError
with raises(TypeError):
    lex({'x':Token('1')})
with raises(KeyError):
    lex({})
for s in ['1e999999999999999999999999','0e-9999999999999999999999','0.'+'1'*5000]:
    with redirect_stderr(io.StringIO()):
        assert diag(dict(x=s)) == ordinary(dict(x=s))
    with raises(OverflowError):
        plan('exact')(dict(x=s))

x = dict(x='0.1',y='0.2')
expr = 'float(x)+float(y)'
assert plan('exact',expr=expr)(x) == '0.3'
assert plan('preserve',expr=expr)(x) == '0.30000000000000004'
stderr = io.StringIO()
with redirect_stderr(stderr):
    assert plan('diagnose',expr=expr)(x) == '0.30000000000000004'
assert 'arithmetic rounding' in stderr.getvalue()
assert plan('exact',expr='('+expr+')-float(x)')(dict(x='1e16',y='1')) == '1.0'
div = 'float(x)/float(y)'
assert plan('exact',expr=div)(dict(x='1',y='3')) == '1/3'
with raises(ValueError):
    plan('exact','json',div)(dict(x='1',y='3'))
with raises(ZeroDivisionError):
    plan('exact',expr=div)(dict(x='1',y='0'))
for op in ('+','-','*','/'):
    code = f'float(x){op}float(y)'
    for a in ('0','-0','1','-1'):
        for b in ('0','-0','1','-1'):
            if op == '/' and float(b)==0:
                continue
            row = dict(x=a,y=b)
            assert plan('exact','float64',code)(row).hex()==plan('python','float64',code)(row).hex()

midpoint = '1.000000059604644775390625000001'
row = dict(x=midpoint)
p32 = plan('preserve','float32')
assert p32(row) == 1+2**-23 and plan('python','float32')(row)==1
stderr = io.StringIO()
with redirect_stderr(stderr):
    assert plan('diagnose','float32')(row)==1
assert 'direct rounding differs' in stderr.getvalue()
assert p32.batch([row,dict(x='1')]).tolist()==[1+2**-23,1]
rng = random.Random(877)
libc = ctypes.CDLL(None)
ref = libc.strtof
ref.argtypes = (ctypes.c_char_p,ctypes.c_void_p)
ref.restype = ctypes.c_float
tokens = [midpoint,'-0','1e500','-1e-500',str(2**128-2**103),str(2**128-2**103-1)]
tokens.extend(f'{rng.randint(-10**24,10**24)}e{rng.randint(-85,30)}' for _ in range(10000))
for s in tokens:
    assert p32(dict(x=s)).hex() == ref(s.encode(),None).hex(), s

for mode in ['python','preserve','exact','diagnose','bogus']:
    cmd = [sys.executable,'-X','weave-numeric='+mode,'-c',
           'import weave; print(weave.compile_numeric("float(x)")({"x":"1.2300"}));print(str(float("1.2300")))']
    proc = subprocess.run(cmd,capture_output=True,text=True)
    if mode == 'bogus':
        assert proc.returncode and 'unknown Weave' in proc.stderr
    else:
        assert proc.returncode == 0, proc.stderr
        assert proc.stdout.splitlines()==['1.2300' if mode=='preserve' else '1.23','1.23']
print(len(tokens), 'strtof comparisons plus policies, spelling, signed zero, errors, CLI and double rounding passed')
