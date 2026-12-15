"""Exercise graph sharing across native transitions and original-PC exits."""
import random
from unittest import TestCase
import expression_graph as graph
from verify_decimal import outcome
from graph_native import numeric_plan as native


def plan(expr,sink='str'):
    return graph.compile_numeric(expr,policy='exact',destination=sink)


def verify():
    x,y,z = 'float(x)','float(y)','float(z)'
    q = f'({x}/{y})'
    p = plan(f'{q}+{q}+{z}')
    assert 'reuse 0' in graph.explain(p)
    r = dict(x='1',y='3',z=' 2 ')
    assert p.probe(r) == ('promote',7,1) and p(r)=='8/3'
    assert p(dict(r,z='1'))=='5/3'
    assert p(dict(r,x='2',z='1'))=='7/3'
    assert p(dict(r,x='-0',z='-0'))=='-0.0'
    raises = TestCase().assertRaises
    with raises(ZeroDivisionError):
        p(dict(x='1',y='0'))
    with raises(KeyError):
        p(dict(x='1',y='3'))
    with raises(OverflowError):
        p(dict(r,x='1e4097'))
    assert plan(f'{q}*{y}').native_spec == graph.algebra.compile_numeric(
        f'{q}*{y}',policy='exact').native_spec
    for policy in ['python','preserve','diagnose']:
        assert graph.compile_numeric(f'{q}+{q}',policy=policy).native_spec is None
    for bad in [bytes([9,0]),bytes([128,0,9,255]),bytes([128,0])*33,
                bytes([128,0,10,0]),bytes([128,0,137,0])]:
        with raises(TypeError):
            native._weave_decimal.run(p,{'x':'1'},(bad,('x',),0),False)
    wide = '+'.join([f'float(k{i})' for i in range(64)]*2)
    many = plan(wide)
    assert graph.explain(many).count(' save ')==32
    assert many({f'k{i}':str(i) for i in range(64)})=='4032.0'
    rng = random.Random(90617)
    edge = ['-0','+0','-1','1','2','-3','7','65537','0.5','1e-512','1e512',
            '1e513','-9223372036854775808','1_2',' 3 ','NaN','٣','bad',None]
    count = 0
    for _ in range(100):
        parts = [x,y,z]
        def combine(a,b):
            return '('+a+rng.choice('+-*/')+b+')'
        for _ in range(4):
            parts.append(combine(rng.choice(parts),rng.choice(parts)))
        expr = combine(combine(parts[-1],rng.choice(parts)),parts[-1])
        for sink in native.SINKS:
            fn = plan(expr,sink)
            for _ in range(50):
                row = {k:rng.choice(edge) for k in 'xyz' if rng.randrange(16)}
                assert outcome(fn,row)==outcome(fn.reference,row),(expr,row,sink)
                count += 1
    print(count,'differential comparisons passed')


if __name__=='__main__':
    verify()
