"""Check exact cancellation, exceptions and fallback at original offsets."""
import random
from unittest import TestCase

import algebra
from verify_decimal import outcome

X,Y,Z = 'float(x)','float(y)','float(z)'


def plan(expr, dest='str'):
    return algebra.compile_numeric(expr,policy='exact',destination=dest)


def verify():
    raises = TestCase().assertRaises
    q = f'{X}/{Y}*{Y}'
    for policy in ['python','diagnose','preserve']:
        a = algebra.compile_numeric(q,policy=policy)
        assert type(a) is algebra.original.Numeric
    for expr in [f'{X}/{Y}*{Z}', f'{X}/({Y}*{Y})', f'{X}*{Y}+{Z}']:
        assert type(plan(expr)) is algebra.original.Numeric
    p = plan(q)
    assert 'KEEP_NONZERO' in algebra.explain(p)
    for d in range(65530,65545):
        row = dict(x='1',y=str(d))
        assert p.probe(row) == ('native',5,1) and p(row)=='1.0'
    assert algebra.original.compile_numeric(q,policy='exact').probe(row | {'y':'65537'})[0]=='promote'
    assert p(dict(x='-0',y='-3'))=='-0.0'
    assert plan(f'{X}+{Y}-{Y}')(dict(x='-0',y='0'))=='0.0'
    assert plan(f'{X}-{Y}+{Y}')(dict(x='-0',y='-0'))=='0.0'
    assert plan(q+'+'+Z).probe(dict(x='2',y='65537',z=' 4 ')) == ('promote',5,1)
    with raises(ZeroDivisionError):
        plan(q+'+'+Z)(dict(x='2',y='-0'))
    with raises(ValueError):
        plan(q+'+'+Z)(dict(x='2',y='bad'))
    with raises(KeyError):
        p(dict(x='2'))
    with raises(OverflowError):
        p(dict(x='2',y='1e4097'))
    with raises(OverflowError):
        p(dict(x='2',y='1'*4097))
    with raises(OverflowError):
        plan(f'{X}*{X}*{Y}/{Y}')(dict(x='1e4096',y='1e4096'))
    class S(str):
        pass
    with raises(TypeError):
        p(dict(x='2',y=S('3')))
    with raises(TypeError):
        p({S('x'):'2','y':'3'})
    templates = [q, f'{X}*{Y}/{Y}', f'{X}+{Y}-{Y}', f'{X}-{Y}+{Y}',
                 f'{X}/{X}',f'{X}-{X}',f'{X}/{Z}/{Y}*{Y}',
                 f'{X}/{Z}+{Y}-{Y}',f'{q}+{Z}-{Z}',f'{q}+{Z}/{Z}',
                 f'{X}/{X}*{X}',f'{X}*({Y}-{Y})',f'{q}/{Z}',f'{Z}+({q})']
    edge = ['0','-0','-1','3','-7','65533','65535','65536','65537','65539',
            '9223372036854775807','-9223372036854775808','1e512','1e-512',
            '1e513','-1e-514','1_000',' 1 ', '٣','nan','inf','bad',None,'']
    rng = random.Random(803)
    count = 0
    for expr in templates:
        plans = [plan(expr,d) for d in algebra.original.SINKS]
        for _ in range(600):
            r = {k:rng.choice(edge) if rng.randrange(2) else str(rng.randint(-999,999))
                 for k in 'xyz' if rng.randrange(20)}
            for fn in plans:
                actual,expected = outcome(fn,r),outcome(fn.reference,r)
                assert actual == expected, (expr,fn.destination,r,actual,expected)
                count += 1
    print(count,'algebra differential checks passed')


if __name__ == '__main__':
    verify()
