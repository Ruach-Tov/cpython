"""Cross-check native computation, promotion, signed zeros and sinks."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import operator
import random
import sys
from unittest import TestCase
from numeric_plan import compile_numeric, SINKS, _weave_decimal

def plan(source, sink='str'):
    return compile_numeric(source, destination=sink, policy='exact')


def outcome(fn, row):
    try:
        value = fn(row)
        return value.hex() if type(value) is float else value
    except (OverflowError, ValueError, KeyError, TypeError, ZeroDivisionError) as exc:
        return type(exc), exc.args


def corpus():
    folder = Path(__file__).resolve().parents[3]/'Lib/test/decimaltestdata'
    if not folder.exists():
        folder = Path(sys.executable).resolve().parent/'Lib/test/decimaltestdata'
    for name, op, fn in [('add','+',operator.add), ('subtract','-',operator.sub),
                         ('multiply','*',operator.mul), ('divide','/',operator.truediv)]:
        p = plan('float(x)'+op+'float(y)', 'rational')
        counts = Counter()
        for line in (folder/(name+'.decTest')).read_text().splitlines():
            fields = line.split()
            if len(fields)<5 or fields[1].lower()!=name or fields[4]!='->' or fields[0].startswith('--'):
                continue
            x,y = (s.strip("'") for s in fields[2:4])
            try:
                # Bound explicit powers before constructing any big integers.
                if any('e' in s.lower() and abs(int(s.lower().split('e')[1]))>4096 for s in (x,y)):
                    raise ValueError
                a,b = Fraction(x),Fraction(y)
                expected = fn(a,b)
            except (ValueError,ZeroDivisionError):
                counts['excluded'] += 1
                continue
            row = dict(x=x,y=y)
            assert p(row) == expected, (line,p(row),expected)
            status,pc,top = p.probe(row)
            counts['native' if status=='boundary' else 'operand' if pc<2 else 'operator'] += 1
        assert counts['native']
        print(name,dict(counts))


def verify():
    if _weave_decimal is None:
        print('native decimal unavailable, reference-only build')
        return
    raises = TestCase().assertRaises
    div = plan('float(x)/float(y)')
    assert div.probe(dict(x='3',y='6')) == ('native',3,1)
    assert div.probe(dict(x='1',y='3')) == ('promote',2,2)
    assert div(dict(x='1',y='3'))=='1/3'
    assert div.probe(dict(x='1',y='0'))[0]=='promote'
    with raises(ZeroDivisionError):
        plan('float(x)/float(y)+float(z)')(dict(x='1',y='0'))
    prefix = plan('float(a)*float(b)+float(x)/float(y)')
    r = dict(a='12.34',b='100',x='1',y='3')
    assert prefix.probe(r)==('promote',5,3)
    assert prefix(r)=='3703/3'
    # Re-enter the interpreter at DIV with the left subtree already computed.
    assert prefix._resume({},5,((1234,0,0),(1,0,0),(3,0,0)))=='3703/3'
    r.update(y='2')
    assert prefix.probe(r)==('native',7,1) and prefix(r)=='1234.5'
    mul = plan('float(x)*float(y)')
    assert mul.probe(dict(x='9223372036854775807',y='7'))==('promote',2,2)
    assert mul.probe(dict(x='9223372036854775807',y='10'))==('native',3,1)
    for bad in [b'',b'\x00',b'\x00\x01',b'\x05\x00',b'\x00\x00'*257,b'\x01\x00']:
        with raises(TypeError):
            _weave_decimal.run(div, {'x':'1'}, (bad, ('x',), 0), False)
    rng = random.Random(772)
    edge = ['-0','-0.0','+0','1','-1','2','-2','3','0.2','.01','2.5e-2',
            '-9223372036854775808','9223372036854775807','9223372036854775808',
            '1e19','1e-19','-4e-18','2e18','5e-512','1e512','-1e513','1e-513',
            '0.10000000000000001','٠.١','1_200',' 3 ', '1e4097','-nan','1e','',None]
    formulas = ['float(x)',*(f'float(x){op}float(y)' for op in '+-*/'),
                '(float(x)+float(y))*(float(x)-float(y))',
                'float(x)*float(y)+float(x)/float(y)']
    count = 0
    for formula in formulas:
        plans = [plan(formula,d) for d in SINKS]
        for i in range(1200):
            if i < 400:
                x,y = rng.choices(edge,k=2)
            else:
                x,y = (f'{rng.randrange(-10**17,10**17)}e{rng.randrange(-26,21)}'
                       for _ in range(2))
            row = dict(x=x,y=y)
            for p in plans:
                result, reference = outcome(p,row), outcome(p.reference,row)
                assert result == reference, (formula,p.destination,row,result,reference)
                count += 1
    print(count,'native/reference comparisons passed')
    # The existing strtof sweep includes many long literals. Force the
    # compact path here, including ties, and require direct realization.
    import ctypes
    strtof = ctypes.CDLL(None).strtof
    strtof.argtypes = (ctypes.c_char_p, ctypes.c_void_p)
    strtof.restype = ctypes.c_float
    direct = plan('float(x)', 'float32')
    samples = ['-0', '0', '16777217', '16777219', '9223372036854775807e18',
               '-9223372036854775808e-18', '1e-18', '-1e-18']
    for _ in range(10000):
        c = rng.randrange(-2**63, 2**63)
        if c%10 == 0:
            c += 1
        samples.append(f'{c}e{rng.randrange(-18,19)}')
    for s in samples:
        row = {'x':s}
        assert direct.probe(row)[0]=='native'
        assert direct(row).hex()==strtof(s.encode(),None).hex(), s
    print(len(samples),'native-only strtof comparisons passed')
    corpus()


if __name__ == '__main__':
    verify()
